import asyncio

from dbus_fast import Variant, PropertyAccess
from dbus_fast.service import ServiceInterface, method, dbus_property

from ..channel import QueueChannel
from ..logs import log
from .constants import (
    BLUEZ, GATT_MANAGER_IFACE, LE_ADV_MANAGER_IFACE, GATT_SERVICE_IFACE,
    GATT_CHRC_IFACE, LE_ADV_IFACE, OBJECT_MANAGER_IFACE, APP_BASE_PATH,
    NUS_SERVICE_UUID, NUS_RX_UUID, NUS_TX_UUID,
)

APP_PATH = f"{APP_BASE_PATH}/app"
SERVICE_PATH = f"{APP_PATH}/service0"
RX_PATH = f"{SERVICE_PATH}/rx"
TX_PATH = f"{SERVICE_PATH}/tx"
ADV_PATH = f"{APP_BASE_PATH}/adv"

TX_CHUNK = 20


class _Service(ServiceInterface):
    def __init__(self):
        super().__init__(GATT_SERVICE_IFACE)

    @dbus_property(access=PropertyAccess.READ)
    def UUID(self) -> "s":
        return NUS_SERVICE_UUID

    @dbus_property(access=PropertyAccess.READ)
    def Primary(self) -> "b":
        return True

    def props(self):
        return {GATT_SERVICE_IFACE: {
            "UUID": Variant("s", NUS_SERVICE_UUID),
            "Primary": Variant("b", True),
        }}


class _RxCharacteristic(ServiceInterface):
    def __init__(self, on_write):
        super().__init__(GATT_CHRC_IFACE)
        self._on_write = on_write

    @dbus_property(access=PropertyAccess.READ)
    def UUID(self) -> "s":
        return NUS_RX_UUID

    @dbus_property(access=PropertyAccess.READ)
    def Service(self) -> "o":
        return SERVICE_PATH

    @dbus_property(access=PropertyAccess.READ)
    def Flags(self) -> "as":
        return ["write", "write-without-response"]

    @method()
    def WriteValue(self, value: "ay", options: "a{sv}"):
        device = options.get("device")
        self._on_write(bytes(value), device.value if device else None)

    def props(self):
        return {GATT_CHRC_IFACE: {
            "UUID": Variant("s", NUS_RX_UUID),
            "Service": Variant("o", SERVICE_PATH),
            "Flags": Variant("as", ["write", "write-without-response"]),
        }}


class _TxCharacteristic(ServiceInterface):
    def __init__(self, on_subscribe, on_unsubscribe):
        super().__init__(GATT_CHRC_IFACE)
        self._value = b""
        self._notifying = False
        self._on_subscribe = on_subscribe
        self._on_unsubscribe = on_unsubscribe

    @dbus_property(access=PropertyAccess.READ)
    def UUID(self) -> "s":
        return NUS_TX_UUID

    @dbus_property(access=PropertyAccess.READ)
    def Service(self) -> "o":
        return SERVICE_PATH

    @dbus_property(access=PropertyAccess.READ)
    def Flags(self) -> "as":
        return ["notify"]

    @dbus_property(access=PropertyAccess.READ)
    def Value(self) -> "ay":
        return self._value

    @method()
    def StartNotify(self):
        if self._notifying:
            return
        self._notifying = True
        self._on_subscribe()

    @method()
    def StopNotify(self):
        self._notifying = False
        self._on_unsubscribe()

    def send(self, data: bytes):
        if not self._notifying:
            return
        for start in range(0, len(data), TX_CHUNK):
            chunk = data[start:start + TX_CHUNK]
            self._value = chunk
            self.emit_properties_changed({"Value": chunk})

    def props(self):
        return {GATT_CHRC_IFACE: {
            "UUID": Variant("s", NUS_TX_UUID),
            "Service": Variant("o", SERVICE_PATH),
            "Flags": Variant("as", ["notify"]),
        }}


class _Application(ServiceInterface):
    def __init__(self, objects):
        super().__init__(OBJECT_MANAGER_IFACE)
        self._objects = objects

    @method()
    def GetManagedObjects(self) -> "a{oa{sa{sv}}}":
        return self._objects


class _Advertisement(ServiceInterface):
    """A BLE advertising packet is only 31 bytes. The 128-bit Nordic UART UUID
    costs 18 of them, so the name and UUID rarely fit together."""

    include_uuid = True
    include_name = True

    def __init__(self, name):
        super().__init__(LE_ADV_IFACE)
        self._name = name

    @dbus_property(access=PropertyAccess.READ)
    def Type(self) -> "s":
        return "peripheral"

    @method()
    def Release(self):
        pass


class _AdvUuidAndName(_Advertisement):
    @dbus_property(access=PropertyAccess.READ)
    def ServiceUUIDs(self) -> "as":
        return [NUS_SERVICE_UUID]

    @dbus_property(access=PropertyAccess.READ)
    def LocalName(self) -> "s":
        return self._name


class _AdvUuidOnly(_Advertisement):
    include_name = False

    @dbus_property(access=PropertyAccess.READ)
    def ServiceUUIDs(self) -> "as":
        return [NUS_SERVICE_UUID]


class _AdvNameOnly(_Advertisement):
    include_uuid = False

    @dbus_property(access=PropertyAccess.READ)
    def LocalName(self) -> "s":
        return self._name


ADV_VARIANTS = (_AdvUuidAndName, _AdvUuidOnly, _AdvNameOnly)

FLAGS_BYTES = 3
UUID128_BYTES = 18


def advert_size(name: str, uuid: bool, named: bool) -> int:
    total = FLAGS_BYTES
    if uuid:
        total += UUID128_BYTES
    if named:
        total += 2 + len(name.encode())
    return total


def _plausible(name: str):
    """Skip variants that cannot physically fit before asking BlueZ."""
    for variant in ADV_VARIANTS:
        if advert_size(name, variant.include_uuid, variant.include_name) <= 31:
            yield variant


class BleTransport:
    name = "ble"

    def __init__(self, bus, adapter, name, handler):
        self._bus = bus
        self._adapter = adapter
        self._name = name
        self._handler = handler
        self._channel = None
        self._advertising = False
        self._tx = None
        self._rx = None
        self._service = None
        self._app = None
        self._adv = None

    async def start(self):
        self._service = _Service()
        self._rx = _RxCharacteristic(self._on_rx)
        self._tx = _TxCharacteristic(self._on_subscribe, self._on_unsubscribe)

        objects = {
            SERVICE_PATH: self._service.props(),
            RX_PATH: self._rx.props(),
            TX_PATH: self._tx.props(),
        }
        self._app = _Application(objects)

        self._bus.export(APP_PATH, self._app)
        self._bus.export(SERVICE_PATH, self._service)
        self._bus.export(RX_PATH, self._rx)
        self._bus.export(TX_PATH, self._tx)

        gatt = await self._manager(GATT_MANAGER_IFACE)
        await gatt.call_register_application(APP_PATH, {})
        log.info("BLE GATT (Nordic UART) application registered")

    async def advertise(self, on: bool):
        if on == self._advertising:
            return
        adv_mgr = await self._manager(LE_ADV_MANAGER_IFACE)

        if not on:
            try:
                await adv_mgr.call_unregister_advertisement(ADV_PATH)
                self._bus.unexport(ADV_PATH)
            except Exception:
                pass
            self._advertising = False
            log.info("BLE advertising stopped")
            return

        errors = []
        for variant in _plausible(self._name):
            size = advert_size(self._name, variant.include_uuid, variant.include_name)
            try:
                self._adv = variant(self._name)
                self._bus.export(ADV_PATH, self._adv)
                await adv_mgr.call_register_advertisement(ADV_PATH, {})
            except Exception as exc:
                errors.append(f"{variant.__name__}: {exc}")
                try:
                    self._bus.unexport(ADV_PATH)
                except Exception:
                    pass
                continue

            self._advertising = True
            log.info("BLE advertising via %s, %d/31 bytes", variant.__name__, size)
            if not variant.include_name:
                log.warning(
                    "%r is too long to advertise next to the UART service UUID, "
                    "phones will see the adapter alias instead. Use 8 characters "
                    "or fewer to show the name directly.", self._name,
                )
            return

        raise RuntimeError(
            "could not register any BLE advertisement (" + "; ".join(errors) + ")"
        )

    async def _manager(self, iface):
        intro = await self._bus.introspect(BLUEZ, self._adapter.path)
        obj = self._bus.get_proxy_object(BLUEZ, self._adapter.path, intro)
        return obj.get_interface(iface)

    def _on_subscribe(self):
        pass

    def _on_unsubscribe(self):
        if self._channel:
            self._channel.close()
            self._channel = None

    def _on_rx(self, data: bytes, device_path):
        if self._channel is None:
            self._start_session(device_path)
        self._channel.feed(data)

    def _start_session(self, device_path):
        async def notify(payload: bytes):
            self._tx.send(payload)

        self._channel = QueueChannel(notify, peer_mac="unknown")
        loop = asyncio.get_running_loop()
        loop.create_task(self._run(device_path))

    async def _run(self, device_path):
        channel = self._channel
        if device_path:
            try:
                channel.peer_mac = await self._adapter.device_address(device_path)
            except Exception:
                pass
        try:
            await self._handler(channel)
        finally:
            if self._channel is channel:
                self._channel = None
