import logging
import sys
from datetime import datetime

from .paths import LOG_DIR

log = logging.getLogger("norac-bt-ssh")


def setup(retention_runs: int, to_console: bool = True, debug: bool = False):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    logfile = LOG_DIR / f"run-{stamp}.log"

    log.setLevel(logging.DEBUG if debug else logging.INFO)
    log.handlers.clear()

    detail = "%(asctime)s %(levelname)-7s %(name)s %(message)s" if debug else \
             "%(asctime)s %(levelname)-7s %(message)s"
    fmt = logging.Formatter(detail, "%H:%M:%S")

    fh = logging.FileHandler(logfile)
    fh.setFormatter(fmt)
    log.addHandler(fh)

    if to_console:
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(fmt)
        log.addHandler(ch)

    if debug:
        log.debug("debug logging enabled, writing to %s", logfile)

    _purge(retention_runs)
    return logfile


def runs() -> list:
    return sorted(LOG_DIR.glob("run-*.log"), reverse=True)


def latest():
    found = runs()
    return found[0] if found else None


def tail(path, lines: int = 80) -> str:
    try:
        content = path.read_text(errors="replace").splitlines()
    except OSError as exc:
        return f"Could not read {path}: {exc}"
    return "\n".join(content[-lines:])


def purge_all() -> int:
    found = runs()
    for item in found:
        try:
            item.unlink()
        except OSError:
            pass
    return len(found)


def _purge(keep: int):
    if keep <= 0:
        return
    for old in sorted(LOG_DIR.glob("run-*.log"))[:-keep]:
        try:
            old.unlink()
        except OSError:
            pass
