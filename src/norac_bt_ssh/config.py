import json
import os
import tarfile
import tempfile
from pathlib import Path

from .paths import CONFIG_DIR, CONFIG_FILE, SECRET_FILE, ALLOWLIST_FILE

DEFAULTS = {
    "device_name": "norac-bt-ssh",
    "rfcomm_enabled": True,
    "rfcomm_channel": 22,
    "ble_enabled": True,
    "discoverable_on_boot": False,
    "pairing_window": 300,
    "idle_timeout": 3600,
    "allowlist_enabled": False,
    "reduce_when_networked": True,
    "log_retention_runs": 20,
    "debug": False,
    "notify": {
        "enabled": False,
        "kind": "telegram",
        "telegram_token": "",
        "telegram_chat_id": "",
        "webhook_url": "",
    },
}


class Config(dict):
    def save(self):
        _atomic_write(CONFIG_FILE, json.dumps(self, indent=2) + "\n", mode=0o640)

    @property
    def notify(self):
        return self.get("notify", DEFAULTS["notify"])


def _merge(base, override):
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def load() -> Config:
    if CONFIG_FILE.exists():
        data = json.loads(CONFIG_FILE.read_text())
    else:
        data = {}
    return Config(_merge(DEFAULTS, data))


def ensure_dir():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    os.chmod(CONFIG_DIR, 0o750)


def _atomic_write(path: Path, content: str, mode: int):
    ensure_dir()
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(content)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def export_bundle(dest: Path) -> Path:
    dest = dest.expanduser().resolve()
    with tarfile.open(dest, "w:gz") as tar:
        for item in (CONFIG_FILE, SECRET_FILE, ALLOWLIST_FILE):
            if item.exists():
                tar.add(item, arcname=item.name)
    return dest


def restore_bundle(src: Path):
    src = src.expanduser().resolve()
    ensure_dir()
    allowed = {CONFIG_FILE.name, SECRET_FILE.name, ALLOWLIST_FILE.name}
    with tarfile.open(src, "r:gz") as tar:
        for member in tar.getmembers():
            name = os.path.basename(member.name)
            if name not in allowed or member.isdir():
                continue
            extracted = tar.extractfile(member)
            if extracted is None:
                continue
            target = CONFIG_DIR / name
            mode = 0o600 if name in (SECRET_FILE.name, ALLOWLIST_FILE.name) else 0o640
            _atomic_write(target, extracted.read().decode(), mode)


def configured() -> bool:
    """True once setup has written a config and a password. Deliberately avoids
    importing auth so this works before dependencies are installed."""
    return CONFIG_FILE.exists() and SECRET_FILE.exists() and SECRET_FILE.stat().st_size > 0
