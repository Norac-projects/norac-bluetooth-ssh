import asyncio
import fcntl
import os
import pty
import signal
import struct
import termios

from .logs import log
from .status import snapshot


def _pick_shell() -> str:
    for candidate in (os.environ.get("SHELL"), "/bin/bash", "/bin/sh"):
        if candidate and os.path.exists(candidate):
            return candidate
    return "/bin/sh"


def _child_env() -> dict:
    """systemd hands the daemon a bare environment, so build a usable one."""
    env = dict(os.environ)
    env.setdefault("HOME", "/root")
    env.setdefault("USER", "root")
    env.setdefault("LOGNAME", "root")
    env.setdefault("PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin")
    env.setdefault("LANG", "C.UTF-8")
    env["TERM"] = env.get("TERM") or "vt100"
    env["SHELL"] = _pick_shell()
    return env


async def run_shell(loop, channel, idle_timeout: int):
    shell = _pick_shell()
    env = _child_env()
    pid, master = pty.fork()
    if pid == 0:
        os.chdir(env["HOME"])
        os.execvpe(shell, [os.path.basename(shell), "-l"], env)
        os._exit(1)

    _set_winsize(master, 24, 80)
    os.set_blocking(master, False)

    done = asyncio.Event()
    idle = _IdleTimer(loop, idle_timeout, done)

    def on_master_readable():
        try:
            data = os.read(master, 4096)
        except OSError:
            data = b""
        if not data:
            done.set()
            return
        idle.touch()
        asyncio.create_task(_safe_write(channel, data, done))

    loop.add_reader(master, on_master_readable)

    async def pump_client():
        try:
            while not done.is_set():
                data = await channel.read()
                if not data:
                    break
                idle.touch()
                os.write(master, data)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.info("client link dropped: %s", exc)
        finally:
            done.set()

    reader = asyncio.create_task(pump_client())
    idle.start()
    try:
        await done.wait()
    finally:
        idle.cancel()
        loop.remove_reader(master)
        reader.cancel()
        _terminate(pid)
        os.close(master)


async def run_monitor(channel):
    await channel.write(b"Norac Bluetooth SSH - monitor mode (read only)\r\n")
    await channel.write(b"Press q to disconnect.\r\n\r\n")
    while True:
        await channel.write(snapshot().encode())
        try:
            data = await asyncio.wait_for(channel.read(), timeout=5)
        except asyncio.TimeoutError:
            continue
        if not data or b"q" in data.lower():
            break


async def _safe_write(channel, data, done):
    try:
        await channel.write(data)
    except Exception as exc:
        log.info("client write failed: %s", exc)
        done.set()


def _set_winsize(fd, rows, cols):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))


def _terminate(pid):
    try:
        os.kill(pid, signal.SIGHUP)
        os.waitpid(pid, 0)
    except ChildProcessError:
        pass
    except OSError:
        pass


class _IdleTimer:
    def __init__(self, loop, timeout, done):
        self._loop = loop
        self._timeout = timeout
        self._done = done
        self._handle = None

    def start(self):
        self._arm()

    def touch(self):
        if self._handle:
            self._handle.cancel()
        self._arm()

    def _arm(self):
        if self._timeout > 0:
            self._handle = self._loop.call_later(self._timeout, self._done.set)

    def cancel(self):
        if self._handle:
            self._handle.cancel()
