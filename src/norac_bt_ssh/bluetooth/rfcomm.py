import asyncio
import os
import socket

from dbus_fast import Variant
from dbus_fast.service import ServiceInterface, method

from ..channel import SocketChannel
from ..logs import log
from .constants import BLUEZ, PROFILE_MANAGER_IFACE, PROFILE_IFACE, SPP_UUID, APP_BASE_PATH

PROFILE_PATH = f"{APP_BASE_PATH}/spp"


class _Profile(ServiceInterface):
    def __init__(self, on_connection):
        super().__init__(PROFILE_IFACE)
        self._on_connection = on_connection

    @method()
    def Release(self):
        pass

    @method()
    def NewConnection(self, device: "o", fd: "h", properties: "a{sv}"):
        sock = socket.socket(
            socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM,
            fileno=os.dup(fd),
        )
        self._on_connection(device, sock)

    @method()
    def RequestDisconnection(self, device: "o"):
        pass


class RfcommTransport:
    name = "rfcomm"

    def __init__(self, bus, adapter, channel: int, handler):
        self._bus = bus
        self._adapter = adapter
        self._channel = channel
        self._handler = handler
        self._profile = None

    async def start(self):
        self._profile = _Profile(self._on_connection)
        self._bus.export(PROFILE_PATH, self._profile)

        intro = await self._bus.introspect(BLUEZ, "/org/bluez")
        obj = self._bus.get_proxy_object(BLUEZ, "/org/bluez", intro)
        manager = obj.get_interface(PROFILE_MANAGER_IFACE)

        options = {
            "Name": Variant("s", "Norac BT SSH"),
            "Role": Variant("s", "server"),
            "Channel": Variant("q", self._channel),
            "RequireAuthentication": Variant("b", False),
            "RequireAuthorization": Variant("b", False),
        }
        await manager.call_register_profile(PROFILE_PATH, SPP_UUID, options)
        log.info("RFCOMM/SPP profile registered on channel %d", self._channel)

    async def stop(self):
        try:
            intro = await self._bus.introspect(BLUEZ, "/org/bluez")
            obj = self._bus.get_proxy_object(BLUEZ, "/org/bluez", intro)
            manager = obj.get_interface(PROFILE_MANAGER_IFACE)
            await manager.call_unregister_profile(PROFILE_PATH)
        except Exception:
            pass

    def _on_connection(self, device_path, sock):
        loop = asyncio.get_running_loop()
        loop.create_task(self._serve(device_path, sock))

    async def _serve(self, device_path, sock):
        try:
            mac = await self._adapter.device_address(device_path)
        except Exception:
            mac = "unknown"
        channel = SocketChannel(asyncio.get_running_loop(), sock, mac)
        await self._handler(channel)
