import argparse
import getpass
import os
import sys
from pathlib import Path

from . import APP_TITLE, VERSION
from . import config
from .privileges import require_root


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="norac-bt-ssh", description=APP_TITLE)
    parser.add_argument("--version", action="version", version=f"{APP_TITLE} {VERSION}")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("setup", help="interactive setup wizard")
    sub.add_parser("run", help="run the daemon in the foreground")
    sub.add_parser("status", help="show current status")
    sub.add_parser("deps", help="check and install dependencies")
    sub.add_parser("passwd", help="change the access password")
    sub.add_parser("uninstall", help="remove service, config and state")

    pair = sub.add_parser("pair", help="open a pairing window")
    pair.add_argument("minutes", nargs="?", type=int, default=5)

    backup = sub.add_parser("backup", help="export config to a file")
    backup.add_argument("path", nargs="?", default="norac-bt-ssh-backup.tar.gz")

    restore = sub.add_parser("restore", help="restore config from a file")
    restore.add_argument("path")

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    require_root()

    if args.command is None:
        _interactive()
        return

    command = args.command
    handlers = {
        "setup": _setup,
        "run": _run,
        "status": _status,
        "deps": _deps,
        "passwd": _passwd,
        "uninstall": uninstall,
        "pair": lambda: _pair(args.minutes),
        "backup": lambda: _backup(args.path),
        "restore": lambda: _restore(args.path),
    }
    try:
        handlers[command]()
    except KeyboardInterrupt:
        print()
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


def _interactive():
    """Bare `./run.sh`: first run goes straight to setup, after that show the menu."""
    from . import menu
    if not config.configured():
        _setup()
        if not config.configured():
            return
    menu.run()


def _setup():
    from . import wizard
    wizard.run()


def _run():
    _require_deps()
    from . import daemon
    daemon.run()


def _status():
    from . import status
    print(status.report())


def _deps():
    from . import deps
    deps.ensure()


def _passwd():
    _require_deps()
    from . import auth
    first = getpass.getpass("New password: ")
    second = getpass.getpass("Confirm: ")
    if first and first == second:
        auth.set_password(first)
        print("Password updated.")
    else:
        print("Passwords did not match.")


def _pair(minutes: int):
    from . import control
    print(control.send(f"pair {minutes * 60}"))


def _backup(path):
    dest = config.export_bundle(Path(path))
    print(f"Config exported to {dest}")


def _restore(path):
    config.restore_bundle(Path(path))
    print("Config restored.")


def uninstall():
    import shutil
    from . import service
    from .paths import CONFIG_DIR, RUN_DIR

    service.uninstall()
    for directory in (CONFIG_DIR, RUN_DIR):
        shutil.rmtree(directory, ignore_errors=True)
    print("Removed service, config and runtime state.")


def _require_deps():
    from . import deps
    missing = deps.check()
    if missing["apt"] or missing["pip"]:
        names = missing["apt"] + missing["pip"]
        raise SystemExit(
            "Missing dependencies: " + ", ".join(names) +
            "\nRun: sudo ./run.sh deps"
        )
