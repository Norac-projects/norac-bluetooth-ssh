import time
from pathlib import Path

from . import config, guide, logs, status, ui
from .status import BOGUS_ADDRESSES


def run():
    ui.clear()
    ui.pulse()
    while True:
        cfg = config.load()
        ui.banner()
        _panel(cfg)

        print()
        ui.item("1", "Status       ", "what the daemon is doing")
        ui.item("2", "Service      ", "start, stop or restart it")
        ui.item("3", "Pair a device", "open a discovery window")
        ui.item("4", "How to connect", "which app to use, and why")
        ui.item("5", "Password     ", "change the access password")
        ui.item("6", "Logs         ", "diagnostics and debug mode")
        ui.item("7", "Backup       ", "save or restore settings")
        ui.item("8", "Setup        ", "run the wizard again")
        ui.item("9", "Uninstall    ", "remove everything")
        ui.item("a", "About        ", "what this is")
        ui.item("0", "Quit")
        print()

        try:
            choice = ui.ask("Pick a number")
        except (EOFError, KeyboardInterrupt):
            print()
            return

        if choice in ("0", "q", ""):
            print("\n  " + ui.style("Stay reachable.", ui.GREY) + "\n")
            return

        handler = HANDLERS.get(choice)
        if handler is None:
            print("  " + ui.warn("That isn't one of the options."))
            _pause()
            continue

        print()
        try:
            handler()
        except (KeyboardInterrupt, EOFError):
            print("\n  " + ui.info("Cancelled."))
        except Exception as exc:
            print("  " + ui.fail(str(exc)))
        _pause()


SERVICE_LABEL = {
    "running": " running",
    "failed": " crashed (see Logs)",
    "stopped": " stopped",
    "missing": " not installed",
}


def _panel(cfg):
    from . import service
    condition = service.state()
    state = status.read_state()
    rows = [
        ("service", ui.dot(condition == "running") + SERVICE_LABEL[condition]),
        ("name", cfg["device_name"]),
    ]
    if state:
        rows.append(("transports", ", ".join(state.get("transports", [])) or "none"))
        address = state.get("address", "?")
        if address.upper() in BOGUS_ADDRESSES:
            address = ui.style(address + "  placeholder!", ui.AMBER)
        rows.append(("adapter", address))
        left = state.get("pairing_seconds_left", 0)
        if state.get("discoverable"):
            label = f" visible, {left // 60}m left" if left else " visible"
        elif state.get("network"):
            label = " hidden (network up)"
        else:
            label = " hidden"
        rows.append(("discoverable", ui.dot(state.get("discoverable", False)) + label))
        rows.append((
            "session",
            ui.dot(state.get("session", False)) +
            (" active" if state.get("session") else " idle"),
        ))
    if cfg["debug"]:
        rows.append(("debug", ui.style("on", ui.AMBER)))
    ui.box(rows, title="Right now")


def _pause():
    try:
        input("\n  " + ui.style("press enter", ui.GREY) + " ")
    except (EOFError, KeyboardInterrupt):
        raise SystemExit(0)
    ui.clear()


def _status():
    ui.heading("Status")
    print(status.report())


def _service():
    from . import service
    ui.heading("Service")
    print("  " + ui.info(f"currently {service.state()}"))
    print()
    ui.item("1", "Start or restart")
    ui.item("2", "Stop")
    ui.item("0", "Back")
    print()
    choice = ui.ask("Pick a number")
    if choice == "1":
        with ui.Spinner("Installing and starting the service"):
            service.install()
        time.sleep(1.5)
        if service.state() == "running":
            print("  " + ui.ok("Service is up and set to start on boot"))
        else:
            print("  " + ui.fail("It started but didn't stay up. Check Logs."))
    elif choice == "2":
        service.stop()
        print("  " + ui.ok("Service stopped"))


def _pair():
    from . import control, service
    ui.heading("Pair a device")

    if not _ensure_running(service):
        return

    minutes = ui.ask("Minutes to stay discoverable", "5")
    try:
        value = max(1, int(minutes))
    except ValueError:
        print("  " + ui.warn("Not a number, using 5 minutes"))
        value = 5
    try:
        reply = control.send(f"pair {value * 60}")
    except control.DaemonNotRunning as exc:
        print("  " + ui.fail(str(exc)))
        return
    print("  " + ui.ok(reply))
    print()
    print("  " + ui.info("Open Bluetooth settings on your phone and pair with"))
    print("       " + ui.style(config.load()["device_name"], ui.CYAN))
    print("  " + ui.info("Pairing outside this window is refused on purpose."))
    guide.after_pairing()


def _ensure_running(service) -> bool:
    """Pairing needs the daemon, it owns the adapter and the pairing agent."""
    condition = service.state()
    if condition == "running":
        return True

    if condition == "missing":
        print("  " + ui.warn("The background service isn't installed yet."))
    elif condition == "failed":
        print("  " + ui.fail("The service is installed but crashed on startup."))
        logs_text = service.recent_logs()
        if logs_text:
            ui.rule("last journal lines")
            print(logs_text)
            ui.rule()
    else:
        print("  " + ui.warn("The service is installed but not running."))

    print()
    if not ui.confirm("Start it now?"):
        print("  " + ui.info("Nothing to pair with until the service is running."))
        return False

    try:
        with ui.Spinner("Starting the service"):
            service.install()
    except Exception as exc:
        print("  " + ui.fail(f"Could not start it: {exc}"))
        return False

    time.sleep(1.5)
    if service.state() != "running":
        print("  " + ui.fail("It started but didn't stay up."))
        logs_text = service.recent_logs()
        if logs_text:
            ui.rule("last journal lines")
            print(logs_text)
            ui.rule()
        return False

    print("  " + ui.ok("Service is running"))
    print()
    return True


def _passwd():
    import getpass
    from . import auth
    ui.heading("Change password")
    first = getpass.getpass("  new password: ")
    second = getpass.getpass("  confirm: ")
    if first and first == second:
        auth.set_password(first)
        print("  " + ui.ok("Password updated"))
    else:
        print("  " + ui.warn("Those didn't match, nothing changed"))


def _logs():
    cfg = config.load()
    ui.heading("Logs and diagnostics")
    found = logs.runs()
    print("  " + ui.info(f"{len(found)} run log(s) in {logs.LOG_DIR}"))
    print("  " + ui.info(f"debug mode is {'on' if cfg['debug'] else 'off'}"))
    print()
    ui.item("1", "Show the latest run log")
    ui.item("2", "Show the service journal", "why it crashed or won't start")
    ui.item("3", "Toggle debug mode")
    ui.item("4", "Delete all logs")
    ui.item("0", "Back")
    print()
    choice = ui.ask("Pick a number")

    if choice == "1":
        newest = logs.latest()
        if newest is None:
            print("  " + ui.warn("No logs yet, start the service first."))
            return
        ui.rule(newest.name)
        print(logs.tail(newest))
        ui.rule()
    elif choice == "2":
        from . import service
        ui.rule("journal")
        print(service.recent_logs(40) or "  nothing recorded yet")
        ui.rule()
    elif choice == "3":
        cfg["debug"] = not cfg["debug"]
        cfg.save()
        print("  " + ui.ok(f"Debug mode {'on' if cfg['debug'] else 'off'}"))
        if cfg["debug"]:
            print("  " + ui.info("Restart the service for it to take effect."))
    elif choice == "4":
        if ui.confirm("Delete every log file?", False):
            print("  " + ui.ok(f"Removed {logs.purge_all()} file(s)"))


def _backup():
    ui.heading("Backup and restore")
    ui.item("1", "Save settings to a file")
    ui.item("2", "Restore settings from a file")
    ui.item("0", "Back")
    print()
    choice = ui.ask("Pick a number")

    if choice == "1":
        dest = ui.ask("Save to", "norac-bt-ssh-backup.tar.gz")
        path = config.export_bundle(Path(dest))
        print("  " + ui.ok(f"Saved to {path}"))
    elif choice == "2":
        src = ui.ask("Backup file")
        if src:
            config.restore_bundle(Path(src))
            print("  " + ui.ok("Settings restored"))


def _setup():
    from . import wizard
    wizard.run()


def _uninstall():
    from .cli import uninstall
    ui.heading("Uninstall")
    print("  " + ui.warn("This removes the service, settings and password."))
    if ui.ask("Type 'yes' to confirm") == "yes":
        uninstall()
        print("  " + ui.ok("All gone"))
    else:
        print("  " + ui.info("Left everything alone"))


HANDLERS = {
    "1": _status,
    "2": _service,
    "3": _pair,
    "4": guide.show,
    "5": _passwd,
    "6": _logs,
    "7": _backup,
    "8": _setup,
    "9": _uninstall,
    "a": guide.about,
}
