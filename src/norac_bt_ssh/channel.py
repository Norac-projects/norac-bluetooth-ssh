import asyncio


class Channel:
    """Raw bidirectional byte stream to a connected client."""

    peer_mac = "unknown"
    transport = "unknown"
    closed = False

    async def read(self) -> bytes:
        raise NotImplementedError

    async def write(self, data: bytes):
        raise NotImplementedError

    def close(self):
        pass

    async def prompt(self, text: str, echo: bool = True, limit: int = 256) -> str:
        await self.write(text.encode())
        return await self._read_line(limit)

    async def _read_line(self, limit: int) -> str:
        buf = bytearray()
        while len(buf) < limit:
            chunk = await self.read()
            if not chunk:
                break
            for byte in chunk:
                if byte in (0x0A, 0x0D):
                    return buf.decode(errors="replace")
                if byte in (0x08, 0x7F):
                    if buf:
                        buf.pop()
                else:
                    buf.append(byte)
        return buf.decode(errors="replace")


class SocketChannel(Channel):
    transport = "rfcomm"

    def __init__(self, loop, sock, peer_mac: str):
        self._loop = loop
        self._sock = sock
        self._sock.setblocking(False)
        self.peer_mac = peer_mac

    async def read(self) -> bytes:
        try:
            return await self._loop.sock_recv(self._sock, 4096)
        except OSError:
            return b""

    async def write(self, data: bytes):
        try:
            await self._loop.sock_sendall(self._sock, data)
        except OSError:
            self.closed = True
            raise

    def fileno(self) -> int:
        return self._sock.fileno()

    def close(self):
        self.closed = True
        try:
            self._sock.close()
        except OSError:
            pass


class QueueChannel(Channel):
    """Backs a BLE session: incoming writes land in a queue, output goes out
    through a supplied notify coroutine."""

    transport = "ble"

    def __init__(self, notify, peer_mac: str):
        self._queue: asyncio.Queue[bytes] = asyncio.Queue()
        self._notify = notify
        self._closed = False
        self.peer_mac = peer_mac

    def feed(self, data: bytes):
        if not self._closed:
            self._queue.put_nowait(data)

    async def read(self) -> bytes:
        if self._closed and self._queue.empty():
            return b""
        return await self._queue.get()

    async def write(self, data: bytes):
        await self._notify(data)

    def close(self):
        self._closed = True
        self.closed = True
        self._queue.put_nowait(b"")
