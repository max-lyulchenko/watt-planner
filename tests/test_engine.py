"""Tests of a system in Home Assistant: sensors, period and writing."""

from datetime import datetime
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from .conftest import (
    AVAILABLE,
    IN_PERIOD,
    PRED_TODAY,
    PRED_TOMORROW,
    PREDICTION,
    REQUIRED,
    REQUIRED_FRACTION,
    STATUS,
    TARGET_FRACTION,
    TARGET_PERCENT,
    local,
)


def value(hass: HomeAssistant, entity_id: str) -> str:
    """Return the state of an entity."""
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state.state


async def test_evening_uses_tomorrow(
    hass: HomeAssistant, setup: MockConfigEntry
) -> None:
    """At 20:00 the prediction for tomorrow gives 62.5 %, written to the targets."""
    assert value(hass, IN_PERIOD) == "on"
    assert value(hass, STATUS) == "ok"
    assert float(value(hass, REQUIRED)) == 62.5
    assert float(value(hass, REQUIRED_FRACTION)) == 0.625
    assert float(value(hass, AVAILABLE)) == pytest.approx(1.8)
    assert float(value(hass, PREDICTION)) == 3.0
    assert hass.states.get(PREDICTION).attributes["source"] == "tomorrow"
    # Rounded to the steps of the targets: 1 and 0.01
    assert float(value(hass, TARGET_PERCENT)) == 62
    assert float(value(hass, TARGET_FRACTION)) == pytest.approx(0.62)


@pytest.mark.parametrize("start_time", [(3, 0)])
async def test_after_midnight_uses_today(
    hass: HomeAssistant, setup: MockConfigEntry
) -> None:
    """At 03:00 the prediction for today, 10 kWh, gives the minimum: 50 %."""
    assert hass.states.get(PREDICTION).attributes["source"] == "today"
    assert float(value(hass, REQUIRED)) == 50
    assert float(value(hass, TARGET_PERCENT)) == 50


@pytest.mark.parametrize("start_time", [(12, 0)])
async def test_outside_period(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """At noon nothing is calculated or written."""
    assert value(hass, IN_PERIOD) == "off"
    assert value(hass, STATUS) == "outside_period"
    assert value(hass, REQUIRED) == "unknown"
    assert float(value(hass, TARGET_PERCENT)) == 80


@pytest.mark.parametrize("start_time", [(17, 59)])
async def test_period_start(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """At 18:00 the period starts and the targets are written."""
    assert float(value(hass, TARGET_PERCENT)) == 80
    freezer.move_to(local(18))
    async_fire_time_changed(hass, local(18))
    await hass.async_block_till_done()
    assert value(hass, IN_PERIOD) == "on"
    assert float(value(hass, TARGET_PERCENT)) == 62


async def test_prediction_changes(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """A new prediction early in the period is followed."""
    hass.states.async_set(PRED_TOMORROW, "0.5", {"unit_of_measurement": "kWh"})
    await hass.async_block_till_done()
    assert float(value(hass, REQUIRED)) == 97
    assert float(value(hass, TARGET_PERCENT)) == 97


async def test_small_change_not_written(
    hass: HomeAssistant, setup: MockConfigEntry
) -> None:
    """A change below Δ_min (5 points) leaves the targets alone."""
    # 3.1 kWh: 60.4 %, against 62 % on the target
    hass.states.async_set(PRED_TOMORROW, "3.1", {"unit_of_measurement": "kWh"})
    await hass.async_block_till_done()
    assert float(value(hass, REQUIRED)) == 60.4
    assert float(value(hass, TARGET_PERCENT)) == 62


async def test_prediction_in_wh(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """A prediction in Wh is converted to kWh."""
    hass.states.async_set(PRED_TOMORROW, "3000", {"unit_of_measurement": "Wh"})
    await hass.async_block_till_done()
    assert float(value(hass, REQUIRED)) == 62.5


async def test_unavailable_prediction_keeps_values(
    hass: HomeAssistant, setup: MockConfigEntry
) -> None:
    """Without a prediction the status says why, and the values stay."""
    hass.states.async_set(PRED_TOMORROW, "unavailable")
    await hass.async_block_till_done()
    assert value(hass, STATUS) == "prediction_unavailable"
    assert float(value(hass, REQUIRED)) == 62.5


@pytest.mark.parametrize(
    "extra_options",
    [{"battery_capacity_entity": "sensor.capacity", "expected_load_unit": "percent"}],
)
async def test_values_from_entities(
    hass: HomeAssistant, setup: MockConfigEntry, extra_options: dict[str, Any]
) -> None:
    """The capacity from an entity wins over the number; the load in %."""
    # Load 1.2 % of 4.8 kWh: no capacity entity yet
    assert value(hass, STATUS) == "capacity_unavailable"
    hass.states.async_set("sensor.capacity", "200")
    await hass.async_block_till_done()
    # E_batt 9.6 kWh, E_load 1.2 % = 0.1152 kWh, BA 2.8848, RBC_raw 0.6995
    assert value(hass, STATUS) == "ok"
    assert float(value(hass, REQUIRED)) == 70.0


async def test_unload(hass: HomeAssistant, setup: MockConfigEntry) -> None:
    """After unloading, changes are no longer followed."""
    assert await hass.config_entries.async_unload(setup.entry_id)
    await hass.async_block_till_done()
    hass.states.async_set(PRED_TOMORROW, "0.5", {"unit_of_measurement": "kWh"})
    await hass.async_block_till_done()
    assert float(value(hass, TARGET_PERCENT)) == 62


async def test_today_ignored_in_evening(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """In the evening a change of today's prediction changes nothing."""
    hass.states.async_set(PRED_TODAY, "0", {"unit_of_measurement": "kWh"})
    await hass.async_block_till_done()
    assert float(value(hass, REQUIRED)) == 62.5


async def test_midnight_turns_to_today(
    hass: HomeAssistant, setup: MockConfigEntry, freezer: FrozenDateTimeFactory
) -> None:
    """At midnight the prediction for today is used."""
    midnight = datetime(2026, 12, 14, 0, 0, tzinfo=local(0).tzinfo)
    freezer.move_to(midnight)
    async_fire_time_changed(hass, midnight)
    await hass.async_block_till_done()
    assert hass.states.get(PREDICTION).attributes["source"] == "today"
    assert float(value(hass, REQUIRED)) == 50
