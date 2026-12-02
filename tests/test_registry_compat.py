"""registry_compat: the device lookups that replace calls HA 2026.9 deprecated."""
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dashie.const import DOMAIN
from types import SimpleNamespace

from custom_components.dashie.registry_compat import (
    all_devices,
    device_by_identifier,
    device_entry_ids,
    device_in_entries,
)


async def test_device_by_identifier_finds_the_entrys_device(hass: HomeAssistant) -> None:
    mine, other = MockConfigEntry(domain=DOMAIN), MockConfigEntry(domain=DOMAIN)
    mine.add_to_hass(hass)
    other.add_to_hass(hass)
    reg = dr.async_get(hass)
    dev = reg.async_get_or_create(config_entry_id=mine.entry_id, identifiers={(DOMAIN, "tablet-1")})

    assert device_by_identifier(reg, (DOMAIN, "tablet-1"), mine.entry_id).id == dev.id
    assert device_by_identifier(reg, (DOMAIN, "tablet-1")).id == dev.id
    assert device_by_identifier(reg, (DOMAIN, "nope"), mine.entry_id) is None
    assert device_by_identifier(reg, (DOMAIN, "nope")) is None
    if hasattr(reg, "async_get_device_by_identifier"):  # per-entry lookup exists (HA 2026.9+)
        assert device_by_identifier(reg, (DOMAIN, "tablet-1"), other.entry_id) is None
    assert dev.id in {d.id for d in all_devices(reg)}


async def test_device_in_entries_on_this_ha(hass: HomeAssistant) -> None:
    mine, other = MockConfigEntry(domain=DOMAIN), MockConfigEntry(domain=DOMAIN)
    mine.add_to_hass(hass)
    other.add_to_hass(hass)
    dev = dr.async_get(hass).async_get_or_create(
        config_entry_id=mine.entry_id, identifiers={(DOMAIN, "tablet-2")})
    assert device_in_entries(dev, {mine.entry_id})
    assert not device_in_entries(dev, {other.entry_id})
    assert not device_in_entries(dev, set())
    assert device_entry_ids(dev) == {mine.entry_id}


def test_device_in_entries_prefers_config_entry_id_where_it_exists() -> None:
    # Newer HA's shape: the single-entry attribute wins, and the deprecated set is never read.
    class NewDevice:
        config_entry_id = "bt-1"

        @property
        def config_entries(self):
            raise AssertionError("deprecated config_entries read on an HA that has config_entry_id")

    assert device_entry_ids(NewDevice()) == {"bt-1"}
    assert device_in_entries(NewDevice(), {"bt-1"})
    assert not device_in_entries(NewDevice(), {"other"})
    # Old HA's shape (2025.1): only the set exists.
    old = SimpleNamespace(config_entries={"bt-1", "x"})
    assert device_in_entries(old, {"bt-1"})
    assert not device_in_entries(old, {"y"})
    assert device_entry_ids(old) == {"bt-1", "x"}
