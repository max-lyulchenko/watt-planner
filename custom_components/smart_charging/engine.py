"""The engine of one system: watches the inputs, calculates, writes the targets."""

from collections.abc import Mapping
from datetime import datetime, time
import logging
from typing import Any

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN, UnitOfEnergy
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.util import dt as dt_util

from .calculation import (
    Inputs,
    InvalidInput,
    Result,
    calculate,
    in_period,
    prediction_source,
    should_write,
    target_value,
    to_percent,
)
from .const import (
    CONF_CAPACITY,
    CONF_CAPACITY_ENTITY,
    CONF_CHARGE_MAX,
    CONF_CHARGE_MIN,
    CONF_LOAD,
    CONF_LOAD_ENTITY,
    CONF_LOAD_UNIT,
    CONF_MIN_CHANGE,
    CONF_PERIOD_END,
    CONF_PERIOD_START,
    CONF_PRED_TODAY,
    CONF_PRED_TOMORROW,
    CONF_TARGETS_FRACTION,
    CONF_TARGETS_PERCENT,
    CONF_VOLTAGE,
    CONF_VOLTAGE_ENTITY,
    DEFAULT_CHARGE_MAX,
    DEFAULT_CHARGE_MIN,
    DEFAULT_MIN_CHANGE,
    DEFAULT_PERIOD_END,
    DEFAULT_PERIOD_START,
    LOAD_UNIT_KWH,
    SCALE_FRACTION,
    SCALE_PERCENT,
    STATUS_OK,
    STATUS_OUTSIDE_PERIOD,
)

_LOGGER = logging.getLogger(__name__)

# Energy units of a sensor, to kWh
_TO_KWH = {
    UnitOfEnergy.WATT_HOUR: 0.001,
    UnitOfEnergy.KILO_WATT_HOUR: 1.0,
    UnitOfEnergy.MEGA_WATT_HOUR: 1000.0,
}


def _parse_time(value: str) -> time:
    parsed = dt_util.parse_time(value)
    if parsed is None:
        raise ValueError(f"Not a time: {value}")
    return parsed


class SmartChargingEngine:
    """Calculates the required charge of one system and writes it to targets."""

    def __init__(self, hass: HomeAssistant, options: Mapping[str, Any]) -> None:
        """Read the options of the entry."""
        self.hass = hass
        self.options = options
        self.t_start = _parse_time(options.get(CONF_PERIOD_START, DEFAULT_PERIOD_START))
        self.t_end = _parse_time(options.get(CONF_PERIOD_END, DEFAULT_PERIOD_END))
        self.result: Result | None = None
        self.status: str = STATUS_OUTSIDE_PERIOD
        self.in_period = False
        self._listeners: list[CALLBACK_TYPE] = []
        self._unsubscribe: list[CALLBACK_TYPE] = []

    # --- Listeners of the entities -----------------------------------------------

    @callback
    def async_add_listener(self, update: CALLBACK_TYPE) -> CALLBACK_TYPE:
        """Call `update` after each evaluation; return a function to stop it."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def _notify(self) -> None:
        for update in list(self._listeners):
            update()

    # --- Start and stop --------------------------------------------------------------

    @property
    def input_entities(self) -> list[str]:
        """Return the entities whose changes start an evaluation."""
        keys = (
            CONF_PRED_TODAY,
            CONF_PRED_TOMORROW,
            CONF_CAPACITY_ENTITY,
            CONF_VOLTAGE_ENTITY,
            CONF_LOAD_ENTITY,
        )
        return [self.options[key] for key in keys if self.options.get(key)]

    @callback
    def async_start(self) -> None:
        """Watch the inputs and the times, and evaluate once now."""
        self._unsubscribe.append(
            async_track_state_change_event(
                self.hass, self.input_entities, self._async_state_changed
            )
        )
        # The start and the end of the period, and midnight, when the
        # prediction used turns from tomorrow to today
        for at in {self.t_start, self.t_end, time(0, 0, 0)}:
            self._unsubscribe.append(
                async_track_time_change(
                    self.hass,
                    self._async_time_reached,
                    hour=at.hour,
                    minute=at.minute,
                    second=at.second,
                )
            )
        self.async_evaluate()

    @callback
    def async_stop(self) -> None:
        """Stop watching."""
        while self._unsubscribe:
            self._unsubscribe.pop()()

    @callback
    def _async_state_changed(self, event: Event[EventStateChangedData]) -> None:
        self.async_evaluate()

    @callback
    def _async_time_reached(self, now: datetime) -> None:
        self.async_evaluate(now)

    # --- Evaluation --------------------------------------------------------------------

    @callback
    def async_evaluate(self, now: datetime | None = None) -> None:
        """Calculate if in the period, then write the targets (sections 2–6).

        Outside the period nothing is calculated or written; the sensors keep
        their last values.
        """
        t = dt_util.as_local(now or dt_util.now()).time()
        self.in_period = in_period(t, self.t_start, self.t_end)
        if not self.in_period:
            self.status = STATUS_OUTSIDE_PERIOD
            self._notify()
            return
        source = prediction_source(t, self.t_start, self.t_end)
        try:
            result = calculate(self._inputs(), source)
        except InvalidInput as err:
            self.status = err.reason
            self._notify()
            return
        self.result = result
        self.status = STATUS_OK
        self._notify()
        self.hass.async_create_task(self._async_write_targets(result), eager_start=True)

    def _inputs(self) -> Inputs:
        options = self.options
        return Inputs(
            e_pred_today=self._energy_kwh(options.get(CONF_PRED_TODAY)),
            e_pred_tomorrow=self._energy_kwh(options.get(CONF_PRED_TOMORROW)),
            c_ah=self._value(CONF_CAPACITY, CONF_CAPACITY_ENTITY),
            u_v=self._value(CONF_VOLTAGE, CONF_VOLTAGE_ENTITY),
            load=self._load(),
            load_unit=options.get(CONF_LOAD_UNIT, LOAD_UNIT_KWH),
            rbc_min=float(options.get(CONF_CHARGE_MIN, DEFAULT_CHARGE_MIN)),
            rbc_max=float(options.get(CONF_CHARGE_MAX, DEFAULT_CHARGE_MAX)),
        )

    def _state_number(self, entity_id: str | None) -> float | None:
        """Return the state of an entity as a number, or None."""
        if not entity_id or (state := self.hass.states.get(entity_id)) is None:
            return None
        if state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        try:
            return float(state.state)
        except ValueError:
            return None

    def _energy_kwh(self, entity_id: str | None) -> float | None:
        """Return the state of an energy sensor in kWh (Wh and MWh converted)."""
        value = self._state_number(entity_id)
        if value is None:
            return None
        state = self.hass.states.get(entity_id)  # type: ignore[arg-type]
        unit = state.attributes.get("unit_of_measurement") if state else None
        return value * _TO_KWH.get(unit, 1.0)

    def _value(self, key: str, entity_key: str) -> float | None:
        """Return a number of the options, from its entity when one is set."""
        if entity_id := self.options.get(entity_key):
            return self._state_number(entity_id)
        value = self.options.get(key)
        return None if value is None else float(value)

    def _load(self) -> float | None:
        """Return L: from its entity (energy converted to kWh), or the number."""
        if entity_id := self.options.get(CONF_LOAD_ENTITY):
            if self.options.get(CONF_LOAD_UNIT, LOAD_UNIT_KWH) == LOAD_UNIT_KWH:
                return self._energy_kwh(entity_id)
            return self._state_number(entity_id)
        value = self.options.get(CONF_LOAD)
        return None if value is None else float(value)

    # --- Targets ------------------------------------------------------------------------

    @property
    def targets(self) -> list[tuple[str, str]]:
        """Return the targets and their scales."""
        return [
            (entity_id, SCALE_PERCENT)
            for entity_id in self.options.get(CONF_TARGETS_PERCENT, [])
        ] + [
            (entity_id, SCALE_FRACTION)
            for entity_id in self.options.get(CONF_TARGETS_FRACTION, [])
        ]

    async def _async_write_targets(self, result: Result) -> None:
        """Write the required charge to each target that differs enough."""
        min_change = float(self.options.get(CONF_MIN_CHANGE, DEFAULT_MIN_CHANGE))
        for entity_id, scale in self.targets:
            state = self.hass.states.get(entity_id)
            if state is None or state.state == STATE_UNAVAILABLE:
                _LOGGER.debug("Target %s is not available", entity_id)
                continue
            attributes = state.attributes
            value = target_value(
                result,
                scale,
                step=_float(attributes.get("step")),
                minimum=_float(attributes.get("min")),
                maximum=_float(attributes.get("max")),
            )
            current = self._state_number(entity_id)
            current_pct = None if current is None else to_percent(current, scale)
            if not should_write(current_pct, to_percent(value, scale), min_change):
                continue
            domain = entity_id.split(".", 1)[0]
            _LOGGER.debug("Writing %s to %s (was %s)", value, entity_id, current)
            try:
                await self.hass.services.async_call(
                    domain,
                    "set_value",
                    {"entity_id": entity_id, "value": value},
                    blocking=True,
                )
            except Exception:
                _LOGGER.exception("Could not write %s to %s", value, entity_id)


def _float(value: Any) -> float | None:
    try:
        return None if value is None else float(value)
    except TypeError, ValueError:
        return None
