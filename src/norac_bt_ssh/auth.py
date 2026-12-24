import os
import time

import bcrypt

from .config import ensure_dir
from .paths import SECRET_FILE, ALLOWLIST_FILE

BACKOFF_BASE = 1.0
BACKOFF_CAP = 60.0
MAX_ATTEMPTS = 8


def set_password(password: str):
    ensure_dir()
    digest = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
    fd = os.open(SECRET_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(digest)


def password_set() -> bool:
    return SECRET_FILE.exists() and SECRET_FILE.stat().st_size > 0


def verify_password(password: str) -> bool:
    if not password_set():
        return False
    digest = SECRET_FILE.read_bytes()
    return bcrypt.checkpw(password.encode(), digest)


def load_allowlist() -> set[str]:
    if not ALLOWLIST_FILE.exists():
        return set()
    macs = set()
    for line in ALLOWLIST_FILE.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            macs.add(line.upper())
    return macs


def mac_allowed(mac: str) -> bool:
    allowed = load_allowlist()
    return not allowed or mac.upper() in allowed


class Backoff:
    """Tracks failed attempts per peer and grows the penalty each time."""

    def __init__(self):
        self._fails: dict[str, int] = {}

    def delay(self, peer: str) -> float:
        count = self._fails.get(peer, 0)
        if count == 0:
            return 0.0
        return min(BACKOFF_BASE * (2 ** (count - 1)), BACKOFF_CAP)

    def fail(self, peer: str) -> int:
        self._fails[peer] = self._fails.get(peer, 0) + 1
        return self._fails[peer]

    def reset(self, peer: str):
        self._fails.pop(peer, None)

    def locked_out(self, peer: str) -> bool:
        return self._fails.get(peer, 0) >= MAX_ATTEMPTS


def sleep_backoff(seconds: float):
    if seconds > 0:
        time.sleep(seconds)
