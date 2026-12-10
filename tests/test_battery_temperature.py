"""GitHub #13 (DevJxn): a battery temperature sensor.

The tablet half adds `batteryTemperature` (Celsius, float) to the device-info
payload. These pin the integration half, above all the OLD-APK case: a tablet
that does not send the field must read UNAVAILABLE, never 0 degrees.
"""
from __future__ import annotations

from unittest.mock import Mock

import pytest
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import UnitOfTemperature
from homeassistant.helpers.entity import EntityCategory

from custom_components.dashie.sensor import DashieBatteryTemperatureSensor


def _entity(data, last_update_success=True):
    coordinator = Mock()
    coordinator.data = data
    coordinator.last_update_success = last_update_success
    coordinator.host = "1.2.3.4"
    coordinator.port = 2323
    return DashieBatteryTemperatureSensor(coordinator, "dev1")


@pytest.mark.parametrize(
    ("payload", "value", "available"),
    [
        ({"batteryTemperature": 31.4}, 31.4, True),
        ({"batteryTemperature": 30}, 30.0, True),
        # A real 0 C reading is a reading, not a missing field.
        ({"batteryTemperature": 0}, 0.0, True),
        # Old APK: field absent -> unavailable, value None (never a fake 0).
        ({"batteryLevel": 80}, None, False),
        ({"batteryTemperature": None}, None, False),
        # Junk on the wire is not a temperature.
        ({"batteryTemperature": "hot"}, None, True),
        ({"batteryTemperature": True}, None, True),
        ({}, None, False),
        (None, None, False),
    ],
)
def test_value_and_availability(payload, value, available):
    entity = _entity(payload)
    assert entity.native_value == value
    assert entity.available is available


def test_coordinator_failure_makes_it_unavailable():
    assert _entity({"batteryTemperature": 31.4}, last_update_success=False).available is False


def test_entity_shape():
    entity = _entity({"batteryTemperature": 31.4})
    assert entity.device_class == SensorDeviceClass.TEMPERATURE
    assert entity.native_unit_of_measurement == UnitOfTemperature.CELSIUS
    assert entity.entity_category == EntityCategory.DIAGNOSTIC
    assert entity.unique_id == "dev1_battery_temperature"
