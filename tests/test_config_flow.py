"""Tests of the config and options flows."""

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest

from custom_components.smart_charging.const import DOMAIN

from .conftest import PRED_TODAY, PRED_TOMORROW, TARGET_PERCENT

PREDICTION = {
    "pred_tomorrow_entity": PRED_TOMORROW,
    "pred_today_entity": PRED_TODAY,
    "period_start": "18:00:00",
    "period_end": "06:00:00",
}
BATTERY = {"battery_capacity": 100, "battery_voltage": 48, "expected_load": 1.2}


async def test_create(hass: HomeAssistant) -> None:
    """Three steps create a system with the defaults of the charge."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Home battery", **PREDICTION}
    )
    assert result["step_id"] == "battery"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], BATTERY)
    assert result["step_id"] == "charging"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"targets_percent": [TARGET_PERCENT]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Home battery"
    options = result["options"]
    assert options["charge_min"] == 50
    assert options["charge_max"] == 97
    assert options["min_change"] == 5
    assert options["expected_load_unit"] == "kwh"
    assert options["targets_percent"] == [TARGET_PERCENT]


async def test_same_start_end(hass: HomeAssistant) -> None:
    """The period needs a start and an end that differ."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Home battery", **PREDICTION, "period_end": "18:00:00"},
    )
    assert result["errors"] == {"base": "same_start_end"}


@pytest.mark.parametrize(
    ("battery", "error"),
    [
        ({"battery_voltage": 48, "expected_load": 1.2}, "no_capacity"),
        ({"battery_capacity": 100, "expected_load": 1.2}, "no_voltage"),
        ({"battery_capacity": 100, "battery_voltage": 48}, "no_load"),
        ({**BATTERY, "battery_capacity": 0}, "no_capacity"),
    ],
)
async def test_battery_errors(hass: HomeAssistant, battery: dict, error: str) -> None:
    """Each battery value needs a number or an entity."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Home battery", **PREDICTION}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], battery)
    assert result["errors"] == {"base": error}


async def test_min_above_max(hass: HomeAssistant) -> None:
    """The minimum charge must be below the maximum."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "Home battery", **PREDICTION}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], BATTERY)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"charge_min": 97, "charge_max": 50}
    )
    assert result["errors"] == {"base": "min_max_charge"}


async def test_options(hass: HomeAssistant, setup) -> None:
    """The options flow changes the settings in the same three steps."""
    result = await hass.config_entries.options.async_init(setup.entry_id)
    assert result["step_id"] == "init"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**PREDICTION, "period_start": "19:00:00"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], BATTERY
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"charge_min": 40, "charge_max": 95, "min_change": 3}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert setup.options["period_start"] == "19:00:00"
    assert setup.options["charge_min"] == 40
    assert setup.options["name"] == "Home battery"
