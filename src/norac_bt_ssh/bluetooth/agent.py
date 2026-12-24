from dbus_fast import DBusError
from dbus_fast.service import ServiceInterface, method

from ..logs import log
from .constants import BLUEZ, AGENT_MANAGER_IFACE, AGENT_IFACE, APP_BASE_PATH

AGENT_PATH = f"{APP_BASE_PATH}/agent"
REJECTED = "org.bluez.Error.Rejected"


class PairingAgent(ServiceInterface):
    """Headless "just works" agent. Pairing is only accepted while the window is
    open, otherwise anyone in range could bond with the device."""

    def __init__(self, is_open, on_paired):
        super().__init__(AGENT_IFACE)
        self._is_open = is_open
        self._on_paired = on_paired

    def _guard(self, device: str):
        if not self._is_open():
            log.warning("pairing attempt from %s refused, window is closed", device)
            raise DBusError(REJECTED, "Pairing window is closed")
        log.info("pairing accepted for %s", device)

    @method()
    def Release(self):
        pass

    @method()
    def RequestPinCode(self, device: "o") -> "s":
        self._guard(device)
        self._on_paired(device)
        return "0000"

    @method()
    def RequestPasskey(self, device: "o") -> "u":
        self._guard(device)
        self._on_paired(device)
        return 0

    @method()
    def DisplayPinCode(self, device: "o", pincode: "s"):
        self._guard(device)

    @method()
    def DisplayPasskey(self, device: "o", passkey: "u", entered: "q"):
        self._guard(device)

    @method()
    def RequestConfirmation(self, device: "o", passkey: "u"):
        self._guard(device)
        self._on_paired(device)

    @method()
    def RequestAuthorization(self, device: "o"):
        self._guard(device)
        self._on_paired(device)

    @method()
    def AuthorizeService(self, device: "o", uuid: "s"):
        # A device that already bonded may reconnect to our profile at any time,
        # the password challenge is what actually gates the shell.
        log.info("service authorised for %s (%s)", device, uuid)

    @method()
    def Cancel(self):
        log.info("pairing cancelled by remote")


async def register(bus, agent):
    bus.export(AGENT_PATH, agent)
    intro = await bus.introspect(BLUEZ, "/org/bluez")
    obj = bus.get_proxy_object(BLUEZ, "/org/bluez", intro)
    manager = obj.get_interface(AGENT_MANAGER_IFACE)
    await manager.call_register_agent(AGENT_PATH, "NoInputNoOutput")
    await manager.call_request_default_agent(AGENT_PATH)
    log.info("pairing agent registered")


async def unregister(bus):
    try:
        intro = await bus.introspect(BLUEZ, "/org/bluez")
        obj = bus.get_proxy_object(BLUEZ, "/org/bluez", intro)
        manager = obj.get_interface(AGENT_MANAGER_IFACE)
        await manager.call_unregister_agent(AGENT_PATH)
    except Exception:
        pass
