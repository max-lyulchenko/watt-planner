"""Fixtures of the Smart Charging tests."""

from datetime import datetime
import sys
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import pytest_socket

from custom_components.smart_charging.const import (
    CONF_CAPACITY,
    CONF_CHARGE_MAX,
    CONF_CHARGE_MIN,
    CONF_LOAD,
    CONF_LOAD_UNIT,
    CONF_MIN_CHANGE,
    CONF_PERIOD_END,
    CONF_PERIOD_START,
    CONF_PRED_TODAY,
    CONF_PRED_TOMORROW,
    CONF_TARGETS_FRACTION,
    CONF_TARGETS_PERCENT,
    CONF_VOLTAGE,
    DOMAIN,
    LOAD_UNIT_KWH,
)

PRED_TODAY = "sensor.solar_forecast_today"
PRED_TOMORROW = "sensor.solar_forecast_tomorrow"
TARGET_PERCENT = "input_number.charge_limit"
TARGET_FRACTION = "input_number.charge_fraction"
REQUIRED = "sensor.home_battery_required_charge"
REQUIRED_FRACTION = "sensor.home_battery_required_charge_fraction"
AVAILABLE = "sensor.home_battery_potential_battery_available"
PREDICTION = "sensor.home_battery_predicted_production_used"
STATUS = "sensor.home_battery_status"
IN_PERIOD = "binary_sensor.home_battery_in_evaluation_period"

if sys.platform == "win32":
    # The Windows event loop wakes itself through a local TCP socket pair,
    # which the socket guard of the test plugin would block. CI runs on Linux
    # with the guard on.
    pytest_socket.disable_socket = lambda *args, **kwargs: None


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load the custom integration in every test."""


def local(hour: int, minute: int = 0) -> datetime:
    """Return a local time on 13 December 2026."""
    return datetime(2026, 12, 13, hour, minute, tzinfo=dt_util.get_default_time_zone())


@pytest.fixture
def extra_options() -> dict[str, Any]:
    """Return options that a test overrides with parametrize."""
    return {}


@pytest.fixture
def options(extra_options: dict[str, Any]) -> dict[str, Any]:
    """Return the options of the entry: 48 V × 100 Ah = 4.8 kWh, load 1.2 kWh."""
    return {
        "name": "Home battery",
        CONF_PRED_TODAY: PRED_TODAY,
        CONF_PRED_TOMORROW: PRED_TOMORROW,
        CONF_PERIOD_START: "18:00:00",
        CONF_PERIOD_END: "06:00:00",
        CONF_CAPACITY: 100,
        CONF_VOLTAGE: 48,
        CONF_LOAD_UNIT: LOAD_UNIT_KWH,
        CONF_LOAD: 1.2,
        CONF_CHARGE_MIN: 50,
        CONF_CHARGE_MAX: 97,
        CONF_MIN_CHANGE: 5,
        CONF_TARGETS_PERCENT: [TARGET_PERCENT],
        CONF_TARGETS_FRACTION: [TARGET_FRACTION],
        **extra_options,
    }


@pytest.fixture
def start_time() -> tuple[int, int]:
    """Return the local hour and minute at the set-up; 20:00 is in the period."""
    return (20, 0)


@pytest.fixture
async def setup(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    options: dict[str, Any],
    start_time: tuple[int, int],
) -> MockConfigEntry:
    """Set up the predictions, the targets at 80 % and the system."""
    freezer.move_to(local(*start_time))
    assert await async_setup_component(
        hass,
        "input_number",
        {
            "input_number": {
                "charge_limit": {"min": 0, "max": 100, "step": 1, "initial": 80},
                "charge_fraction": {
                    "min": 0,
                    "max": 1,
                    "step": 0.01,
                    "initial": 0.8,
                },
            }
        },
    )
    hass.states.async_set(PRED_TODAY, "10.0", {"unit_of_measurement": "kWh"})
    hass.states.async_set(PRED_TOMORROW, "3.0", {"unit_of_measurement": "kWh"})
    entry = MockConfigEntry(domain=DOMAIN, title="Home battery", options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
