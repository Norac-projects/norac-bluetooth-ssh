import json
import socket
import threading
import urllib.parse
import urllib.request
from datetime import datetime

from .logs import log


def announce(cfg: dict, peer: str, transport: str):
    settings = cfg.get("notify", {})
    if not settings.get("enabled"):
        return

    host = socket.gethostname()
    when = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    text = f"[{host}] Bluetooth SSH connection\ntransport: {transport}\npeer: {peer}\ntime: {when}"

    threading.Thread(target=_send, args=(settings, text), daemon=True).start()


def _send(settings: dict, text: str):
    try:
        if settings.get("kind") == "telegram":
            _telegram(settings, text)
        else:
            _webhook(settings, text)
    except Exception as exc:
        log.warning("notification failed: %s", exc)


def _telegram(settings: dict, text: str):
    token = settings.get("telegram_token")
    chat = settings.get("telegram_chat_id")
    if not token or not chat:
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    body = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=10)


def _webhook(settings: dict, text: str):
    url = settings.get("webhook_url")
    if not url:
        return
    body = json.dumps({"text": text}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=10)
