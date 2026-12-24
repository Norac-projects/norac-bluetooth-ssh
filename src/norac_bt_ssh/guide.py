from . import config, ui
from .bluetooth.constants import SPP_UUID, NUS_SERVICE_UUID


def show():
    cfg = config.load()
    name = cfg["device_name"]

    ui.heading("How to connect")
    print("  " + ui.warn("Pairing is not connecting."))
    print("  " + ui.style(
        "Your phone's Bluetooth settings can only connect audio and keyboard", ui.GREY))
    print("  " + ui.style(
        "devices. There is no system screen for a serial connection, so the", ui.GREY))
    print("  " + ui.style(
        "Connect button there does nothing. Use a terminal app instead.", ui.GREY))
    print()
    print("  " + ui.info("The password prompt appears inside the app, not on the phone's"))
    print("       Bluetooth screen.")

    ui.rule("Android  ·  classic Bluetooth, the fast one")
    print("  " + ui.style("RFTERM", ui.CYAN) + "  github.com/hxxr/rfterm")
    print("       A proper terminal. Arrow keys, Ctrl, vim and nano all work.")
    print("       Pick " + ui.style(name, ui.CYAN) + " from the paired list and connect.")
    print()
    print("  " + ui.style("Serial Bluetooth Terminal", ui.CYAN) + "  (Play Store)")
    print("       Easier to install, but line based, so full screen programs")
    print("       like vim will look wrong. Fine for quick commands.")
    print("       Menu > Devices > Bluetooth Classic > " + name)

    ui.rule("iPhone and iPad  ·  BLE only")
    print("  " + ui.style("nRF Connect", ui.CYAN) + " or " + ui.style("nRF Toolbox", ui.CYAN))
    print("       Apple does not let apps use classic serial, so iOS goes over")
    print("       BLE. Connect, then open the UART service.")

    ui.rule("Laptop  ·  Linux or macOS")
    print("  sudo rfcomm connect /dev/rfcomm0 " + ui.style("<pi-mac>", ui.GREY) +
          f" {cfg['rfcomm_channel']}")
    print("  screen /dev/rfcomm0")

    ui.rule("If an app asks for details")
    ui.box([
        ("device name", name),
        ("rfcomm channel", str(cfg["rfcomm_channel"])),
        ("spp uuid", SPP_UUID),
        ("ble uart uuid", NUS_SERVICE_UUID),
    ])
    print()
    print("  " + ui.info("Most apps find these automatically, entering them is rarely needed."))


def after_pairing():
    cfg = config.load()
    print()
    print("  " + ui.info("Paired devices land in your phone's saved list and look idle."))
    print("  " + ui.info("That is normal. Open a terminal app and connect to"))
    print("       " + ui.style(cfg["device_name"], ui.CYAN) +
          ui.style("  - the password prompt appears there.", ui.GREY))


def about():
    from . import APP_TITLE, VERSION

    ui.heading("About")
    print("  " + ui.style(APP_TITLE, ui.BOLD, ui.CYAN) + ui.style(f"  v{VERSION}", ui.GREY))
    print()
    print("  A way back into a headless Linux box over Bluetooth when the")
    print("  network has let you down. Wrong wifi, no DHCP, mistyped netplan,")
    print("  moved house. The board is right there, so talk to it directly.")
    print()
    print("  " + ui.style("Part of Norac Projects", ui.GREY))
    print("  " + ui.style("MIT licensed, use it however you like", ui.GREY))
    print()
    ui.box([
        ("built with", "Python 3.13, BlueZ, systemd"),
        ("transports", "RFCOMM (SPP) and BLE (Nordic UART)"),
        ("tested on", "Raspberry Pi OS, DietPi, Armbian"),
    ])
