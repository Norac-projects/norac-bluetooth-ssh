from dbus_fast import Variant

from .constants import (
    BLUEZ, ADAPTER_IFACE, DEVICE_IFACE, OBJECT_MANAGER_IFACE, PROPERTIES_IFACE,
)


async def find_adapter(bus) -> str:
    intro = await bus.introspect(BLUEZ, "/")
    root = bus.get_proxy_object(BLUEZ, "/", intro)
    manager = root.get_interface(OBJECT_MANAGER_IFACE)
    objects = await manager.call_get_managed_objects()
    for path, interfaces in objects.items():
        if ADAPTER_IFACE in interfaces:
            return path
    raise RuntimeError("No Bluetooth adapter found. Is the controller present and up?")


class Adapter:
    def __init__(self, bus, path):
        self._bus = bus
        self.path = path
        self._iface = None

    async def connect(self):
        intro = await self._bus.introspect(BLUEZ, self.path)
        obj = self._bus.get_proxy_object(BLUEZ, self.path, intro)
        self._iface = obj.get_interface(ADAPTER_IFACE)

    async def address(self) -> str:
        return await self._iface.get_address()

    async def power_on(self):
        await self._iface.set_powered(True)

    async def set_name(self, name: str):
        await self._iface.set_alias(name)

    async def set_discoverable(self, on: bool, timeout: int = 0):
        await self._iface.set_discoverable_timeout(timeout)
        await self._iface.set_discoverable(on)
        await self._iface.set_pairable(on)

    async def discoverable(self) -> bool:
        return await self._iface.get_discoverable()

    async def device_address(self, device_path: str) -> str:
        intro = await self._bus.introspect(BLUEZ, device_path)
        obj = self._bus.get_proxy_object(BLUEZ, device_path, intro)
        props = obj.get_interface(PROPERTIES_IFACE)
        value = await props.call_get(DEVICE_IFACE, "Address")
        return value.value

    async def trust(self, device_path: str):
        """Bonded devices need Trusted set or BlueZ re-asks for authorisation on
        every reconnect, which nothing is around to answer on a headless box."""
        intro = await self._bus.introspect(BLUEZ, device_path)
        obj = self._bus.get_proxy_object(BLUEZ, device_path, intro)
        props = obj.get_interface(PROPERTIES_IFACE)
        await props.call_set(DEVICE_IFACE, "Trusted", Variant("b", True))

    async def set_pairable(self, on: bool, timeout: int = 0):
        await self._iface.set_pairable_timeout(timeout)
        await self._iface.set_pairable(on)
