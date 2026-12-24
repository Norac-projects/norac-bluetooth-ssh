import asyncio
import os
import time

from dbus_fast.aio import MessageBus
from dbus_fast.constants import BusType

from . import auth, config, net, notify
from .channel import Channel
from .logs import log, setup as setup_logs
from .paths import CONTROL_SOCKET, RUN_DIR
from .shell import run_shell, run_monitor
from .status import write_state, BOGUS_ADDRESSES
from .bluetooth.adapter import Adapter, find_adapter
from .bluetooth.agent import PairingAgent, register as register_agent
from .bluetooth.rfcomm import RfcommTransport
from .bluetooth.ble import BleTransport

BANNER = "\r\nNorac Bluetooth SSH\r\n"


class Daemon:
    def __init__(self, cfg: config.Config):
        self.cfg = cfg
        self.bus = None
        self.adapter = None
        self.address = "unknown"
        self.transports = []
        self.backoff = auth.Backoff()
        self._ble = None
        self._session_busy = False
        self._session_channel = None
        self._pairing_until = 0.0

    async def run(self):
        self.bus = await MessageBus(
            bus_type=BusType.SYSTEM, negotiate_unix_fd=True
        ).connect()

        adapter_path = await find_adapter(self.bus)
        self.adapter = Adapter(self.bus, adapter_path)
        await self.adapter.connect()
        await self.adapter.power_on()
        await self.adapter.set_name(self.cfg["device_name"])

        self.address = await self.adapter.address()
        log.info("adapter %s at %s", adapter_path, self.address)
        if self.address.upper() in BOGUS_ADDRESSES:
            log.warning(
                "adapter reports placeholder address %s - the controller has no "
                "programmed MAC, pairing will be unreliable until it is fixed",
                self.address,
            )

        agent = PairingAgent(self.pairing_open, self._trust_later)
        await register_agent(self.bus, agent)

        if self.cfg["rfcomm_enabled"]:
            rfcomm = RfcommTransport(
                self.bus, self.adapter, self.cfg["rfcomm_channel"], self.handle
            )
            try:
                await rfcomm.start()
                self.transports.append(rfcomm)
            except Exception as exc:
                log.error("classic RFCOMM unavailable: %s", exc)

        if self.cfg["ble_enabled"]:
            ble = BleTransport(
                self.bus, self.adapter, self.cfg["device_name"], self.handle
            )
            try:
                await ble.start()
                self._ble = ble
                self.transports.append(ble)
            except Exception as exc:
                log.error("BLE unavailable: %s", exc)

        if not self.transports:
            raise RuntimeError(
                "Neither Bluetooth transport could start. Check that the adapter "
                "is present and bluetooth.service is running."
            )

        await self._apply_exposure()
        await self._start_control_server()
        asyncio.create_task(self._watchdog())
        await self._write_state()

        log.info("ready, transports: %s", ", ".join(t.name for t in self.transports))
        await asyncio.Event().wait()

    def _reclaim_stale(self) -> bool:
        """A dropped phone can leave the session flag set. If the old link is
        gone, take it back instead of locking the device out until a restart."""
        previous = self._session_channel
        if previous is None or previous.closed:
            log.warning("previous session was stale, reclaiming it")
            self._session_busy = False
            self._session_channel = None
            return True
        return False

    def pairing_open(self) -> bool:
        return time.monotonic() < self._pairing_until

    def _trust_later(self, device_path: str):
        asyncio.create_task(self._trust(device_path))

    async def _trust(self, device_path: str):
        await asyncio.sleep(2)
        try:
            await self.adapter.trust(device_path)
            log.info("trusted %s for silent reconnects", device_path)
        except Exception as exc:
            log.warning("could not trust %s: %s", device_path, exc)

    async def handle(self, channel: Channel):
        peer = channel.peer_mac
        log.info("connection from %s over %s", peer, channel.transport)
        try:
            if self.cfg["allowlist_enabled"] and not auth.mac_allowed(peer):
                await channel.write(b"Device not allowed.\r\n")
                log.warning("rejected %s, not on the allow list", peer)
                return

            if not await self._authenticate(channel, peer):
                return

            if self._session_busy and not self._reclaim_stale():
                await channel.write(b"A session is already active. Try later.\r\n")
                log.info("refused %s, another session is live", peer)
                return

            self._session_busy = True
            self._session_channel = channel
            await self._write_state()
            notify.announce(self.cfg, peer, channel.transport)
            try:
                await self._menu(channel)
            finally:
                self._session_busy = False
                self._session_channel = None
                await self._write_state()
        except Exception as exc:
            log.info("session ended for %s: %s", peer, exc)
        finally:
            channel.close()
            log.info("disconnected %s", peer)

    async def _authenticate(self, channel, peer) -> bool:
        await channel.write(BANNER.encode())
        for _ in range(auth.MAX_ATTEMPTS):
            delay = self.backoff.delay(peer)
            if delay:
                await channel.write(f"wait {int(delay)}s\r\n".encode())
                await asyncio.sleep(delay)
            password = await channel.prompt("password: ")
            if not password:
                return False
            if auth.verify_password(password):
                self.backoff.reset(peer)
                log.info("authenticated %s", peer)
                return True
            self.backoff.fail(peer)
            log.warning("bad password from %s", peer)
            await channel.write(b"denied\r\n")
            if self.backoff.locked_out(peer):
                await channel.write(b"too many attempts\r\n")
                break
        return False

    async def _menu(self, channel):
        await channel.write(b"\r\n1) shell   2) status   3) change password\r\n")
        choice = (await channel.prompt("> ")).strip()
        loop = asyncio.get_running_loop()
        if choice == "2":
            await run_monitor(channel)
        elif choice == "3":
            await self._change_password(channel)
        else:
            await channel.write(b"starting shell\r\n")
            await run_shell(loop, channel, self.cfg["idle_timeout"])

    async def _change_password(self, channel):
        new = await channel.prompt("new password: ")
        confirm = await channel.prompt("confirm: ")
        if new and new == confirm:
            auth.set_password(new)
            await channel.write(b"password updated\r\n")
        else:
            await channel.write(b"passwords did not match\r\n")

    async def open_pairing(self, seconds: int):
        self._pairing_until = time.monotonic() + seconds
        await self._apply_exposure()
        await self._write_state()
        log.info("pairing window open for %ds", seconds)

    async def _apply_exposure(self):
        if self.pairing_open():
            await self.adapter.set_discoverable(True)
            await self.adapter.set_pairable(True)
            await self._advertise(True)
            return

        networked = self.cfg["reduce_when_networked"] and net.has_network()
        open_classic = self.cfg["discoverable_on_boot"] and not networked
        await self.adapter.set_discoverable(open_classic)
        await self.adapter.set_pairable(open_classic)
        await self._advertise(True)

    async def _advertise(self, on: bool):
        """Advertising is a convenience, never a reason to take the daemon down."""
        if not self._ble:
            return
        try:
            await self._ble.advertise(on)
        except Exception as exc:
            log.error("BLE advertising failed, classic Bluetooth still works: %s", exc)
            if self._ble in self.transports:
                self.transports.remove(self._ble)
            self._ble = None

    async def _watchdog(self):
        """Keeps exposure in step with the pairing window and the network, and
        refreshes the state file so --status never shows something stale."""
        was_open = False
        last_net = None
        while True:
            await asyncio.sleep(5)
            now_open = self.pairing_open()
            now_net = net.has_network()
            if now_open != was_open:
                if not now_open:
                    log.info("pairing window closed")
                was_open = now_open
                await self._apply_exposure()
            elif now_net != last_net and not now_open:
                await self._apply_exposure()
            last_net = now_net
            await self._write_state()

    async def _write_state(self):
        try:
            discoverable = await self.adapter.discoverable()
        except Exception:
            discoverable = False
        remaining = max(0, int(self._pairing_until - time.monotonic()))
        write_state({
            "transports": [t.name for t in self.transports],
            "device_name": self.cfg["device_name"],
            "address": self.address,
            "rfcomm_channel": self.cfg["rfcomm_channel"],
            "discoverable": discoverable,
            "pairing_seconds_left": remaining,
            "network": net.has_network(),
            "session": self._session_busy,
        })

    async def _start_control_server(self):
        RUN_DIR.mkdir(parents=True, exist_ok=True)
        if CONTROL_SOCKET.exists():
            CONTROL_SOCKET.unlink()
        await asyncio.start_unix_server(self._control, path=str(CONTROL_SOCKET))
        os.chmod(CONTROL_SOCKET, 0o600)

    async def _control(self, reader, writer):
        try:
            parts = (await reader.readline()).decode().split()
            if parts and parts[0] == "pair":
                seconds = int(parts[1]) if len(parts) > 1 else self.cfg["pairing_window"]
                await self.open_pairing(seconds)
                writer.write(f"discoverable for {seconds // 60} minute(s)\n".encode())
            else:
                writer.write(b"unknown command\n")
            await writer.drain()
        finally:
            writer.close()


def run():
    cfg = config.load()
    setup_logs(cfg["log_retention_runs"], to_console=not _under_systemd(), debug=cfg["debug"])
    log.info("starting")
    try:
        asyncio.run(Daemon(cfg).run())
    except KeyboardInterrupt:
        pass


def _under_systemd() -> bool:
    return os.environ.get("INVOCATION_ID") is not None
