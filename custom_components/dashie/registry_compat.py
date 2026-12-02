"""Device registry access that works on every HA this integration supports.

HA 2026.9 deprecated using ``device_registry.devices`` as a mapping (``.values()``,
``[id]``): it logs for custom integrations now and breaks in 2027.9. Iterating it is
the supported way, and yields ``DeviceEntry`` values there; on older HA (2025.1) the
same iteration yields device ids. ``all_devices`` hides the difference.

HA 2026.9 also deprecated ``async_get_device(identifiers=...)`` (identifiers are no longer
unique across config entries); ``device_by_identifier`` uses the per-entry lookup that
replaced it where it exists.

``DeviceEntry.config_entries`` is deprecated too (a device now belongs to a single config
entry; GitHub #9) and stops working in HA 2027.10.0. ``device_in_entries`` reads its
replacement, ``config_entry_id``, where it exists (``device_entry_ids``).
"""
from __future__ import annotations

from collections.abc import Iterator

from homeassistant.helpers import device_registry as dr


def all_devices(registry: dr.DeviceRegistry) -> Iterator[dr.DeviceEntry]:
    """Every device in the registry, as entries, on old and new HA alike."""
    devices = registry.devices
    for item in list(devices):
        yield item if isinstance(item, dr.DeviceEntry) else devices[item]


def device_by_identifier(
    registry: dr.DeviceRegistry, identifier: tuple[str, str], config_entry_id: str | None = None
) -> dr.DeviceEntry | None:
    """The device with ``identifier``: within ``config_entry_id`` when given, else the first anywhere."""
    if config_entry_id is not None and hasattr(registry, "async_get_device_by_identifier"):
        return registry.async_get_device_by_identifier(identifier, config_entry_id)
    if hasattr(registry, "async_get_device_by_identifier"):
        return next((d for d in all_devices(registry) if identifier in d.identifiers), None)
    return registry.async_get_device(identifiers={identifier})



def device_entry_ids(device: dr.DeviceEntry) -> set[str]:
    """The config entry id(s) ``device`` belongs to, on old and new HA alike.

    Newer HA has ``config_entry_id`` (one entry per device). The floor hacs.json declares
    (2025.1) has only the ``config_entries`` set, and is not deprecated there, so the set
    is read only when the new attribute does not exist.
    """
    if hasattr(device, "config_entry_id"):
        return {device.config_entry_id} if device.config_entry_id else set()
    return set(device.config_entries)


def device_in_entries(device: dr.DeviceEntry, entry_ids: set[str]) -> bool:
    """True when ``device`` belongs to one of ``entry_ids``."""
    return bool(device_entry_ids(device) & entry_ids)
