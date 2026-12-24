import getpass

from . import config, deps, service, ui

STEPS = 5


def run():
    ui.clear()
    ui.banner("First time setup")
    print("  " + ui.style("Five quick steps. Nothing is applied until you confirm.", ui.GREY))
    cfg = config.load()

    if not _step_deps():
        print()
        print("  " + ui.fail("Dependencies are still missing, so setup can't continue."))
        print("  " + ui.info("Fix the errors above and run setup again."))
        return

    _step_name(cfg)
    _step_password()
    _step_discoverable(cfg)
    _step_idle(cfg)
    cfg.save()
    _step_service()

    print()
    ui.rule()
    print("  " + ui.ok("Setup complete"))
    print()
    print("  " + ui.info("Next: pair a phone from the menu, then connect with a"))
    print("       terminal app. Menu option 4 explains which app and why the")
    print("       phone's own Connect button will not work.")
    print()


def _step(number: int, title: str):
    ui.heading(f"Step {number}/{STEPS}  ·  {title}")


def _step_deps() -> bool:
    _step(1, "Dependencies")
    missing = deps.check()
    if not missing["apt"] and not missing["pip"]:
        print("  " + ui.ok("Everything needed is already here"))
        return True

    for pkg in missing["apt"] + missing["pip"]:
        print("  " + ui.warn(f"missing: {pkg}"))
    print()
    if not ui.confirm("Install them now?"):
        return False
    try:
        deps.install(missing)
    except Exception as exc:
        print("  " + ui.fail(str(exc)))
        return False
    remaining = deps.check()
    if remaining["apt"] or remaining["pip"]:
        for pkg in remaining["apt"] + remaining["pip"]:
            print("  " + ui.fail(f"still missing: {pkg}"))
        return False
    print("  " + ui.ok("Dependencies ready"))
    return True


def _step_name(cfg):
    _step(2, "Bluetooth name")
    print("  " + ui.style("This is what your phone will show in its device list.", ui.GREY))
    print()
    cfg["device_name"] = ui.ask("Device name", cfg["device_name"])


def _step_password():
    _step(3, "Access password")
    from . import auth

    print("  " + ui.style("Asked for on every connection, stored hashed.", ui.GREY))
    print()
    if auth.password_set() and not ui.confirm("A password is already set. Replace it?", False):
        return
    while True:
        first = getpass.getpass("  password: ")
        second = getpass.getpass("  confirm: ")
        if first and first == second:
            auth.set_password(first)
            print("  " + ui.ok("Password saved"))
            return
        print("  " + ui.warn("Those didn't match, try again"))


def _step_discoverable(cfg):
    _step(4, "Discoverability")
    print("  " + ui.style("On boot: easier, but the device stays visible.", ui.GREY))
    print("  " + ui.style("On demand: hidden until you open a pairing window.", ui.GREY))
    print()
    cfg["discoverable_on_boot"] = ui.confirm("Be discoverable on boot?", False)


def _step_idle(cfg):
    _step(5, "Idle timeout")
    print("  " + ui.style("An idle session disconnects itself after this long.", ui.GREY))
    print()
    raw = ui.ask("Minutes", str(cfg["idle_timeout"] // 60))
    try:
        cfg["idle_timeout"] = max(0, int(raw)) * 60
    except ValueError:
        print("  " + ui.warn("Not a number, keeping the previous value"))


def _step_service():
    ui.heading("Almost done  ·  Background service")
    print("  " + ui.style("Runs at boot and restarts itself if it crashes.", ui.GREY))
    print()
    if ui.confirm("Install and enable it now?"):
        try:
            with ui.Spinner("Installing the systemd service"):
                service.install()
            print("  " + ui.ok("Service installed and running"))
        except Exception as exc:
            print("  " + ui.fail(f"Could not install the service: {exc}"))
    else:
        print("  " + ui.info("Skipped. You can start it later from the menu."))
