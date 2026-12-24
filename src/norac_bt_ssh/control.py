import socket

from .paths import CONTROL_SOCKET


class DaemonNotRunning(RuntimeError):
    pass


def send(command: str) -> str:
    if not CONTROL_SOCKET.exists():
        raise DaemonNotRunning("The daemon is not running, so nothing is listening for pairing.")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        try:
            sock.connect(str(CONTROL_SOCKET))
        except OSError as exc:
            raise DaemonNotRunning(f"Could not reach the daemon: {exc}") from None
        sock.sendall((command + "\n").encode())
        return sock.recv(4096).decode().strip()
