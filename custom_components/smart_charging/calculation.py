"""The calculation of Smart Charging, as in docs/CALCULATION.md.

Pure functions, without Home Assistant, so that they can be tested apart.
The names follow the document: E_pred, E_batt, E_load, BA, RBC_raw, RBCp and
RBC_pct. Only the *predicted* production is used, never the actual one.
"""

from dataclasses import dataclass
from datetime import time
import math

from .const import (
    LOAD_UNIT_PERCENT,
    SCALE_FRACTION,
    SOURCE_TODAY,
    SOURCE_TOMORROW,
    STATUS_CAPACITY_UNAVAILABLE,
    STATUS_INVALID_BATTERY,
    STATUS_LOAD_UNAVAILABLE,
    STATUS_PREDICTION_UNAVAILABLE,
    STATUS_VOLTAGE_UNAVAILABLE,
)


class InvalidInput(Exception):
    """An input is missing or wrong; `reason` is a status of the status sensor."""

    def __init__(self, reason: str) -> None:
        """Keep the reason."""
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Inputs:
    """The inputs of one calculation; None where an input has no number."""

    e_pred_today: float | None  # kWh, predicted production today
    e_pred_tomorrow: float | None  # kWh, predicted production tomorrow
    c_ah: float | None  # Ah, battery capacity
    u_v: float | None  # V, battery voltage
    load: float | None  # L: kWh, or % of the battery energy
    load_unit: str  # L_unit: "kwh" or "percent"
    rbc_min: float  # %, minimum charge
    rbc_max: float  # %, maximum charge


@dataclass(frozen=True)
class Result:
    """The values of one calculation."""

    source: str  # "today" or "tomorrow": which prediction E_pred is
    e_pred: float  # kWh, predicted production used
    e_batt: float  # kWh, battery energy
    e_load: float  # kWh, expected load
    ba: float  # kWh, potential battery available
    rbc_raw: float  # required charge before the limits
    rbcp: float  # required charge, fraction 0…1
    rbc_pct: float  # required charge, %


def crosses_midnight(t_start: time, t_end: time) -> bool:
    """Return whether the evaluation period goes on past midnight."""
    return t_start > t_end


def in_period(t: time, t_start: time, t_end: time) -> bool:
    """Return whether `t` is in the evaluation period (section 2)."""
    if crosses_midnight(t_start, t_end):
        return t >= t_start or t < t_end
    return t_start <= t < t_end


def prediction_source(t: time, t_start: time, t_end: time) -> str:
    """Return which predicted production to use at `t` (section 3).

    In the evening, before midnight, the prediction for tomorrow; after
    midnight, until the end of the period, the prediction for today.
    """
    if crosses_midnight(t_start, t_end) and t >= t_start:
        return SOURCE_TOMORROW
    return SOURCE_TODAY


def _number(value: float | None) -> bool:
    return value is not None and math.isfinite(value)


def calculate(inputs: Inputs, source: str) -> Result:
    """Calculate the required charge (section 4).

    Raises InvalidInput when an input has no number or the battery has no
    energy.
    """
    e_pred = (
        inputs.e_pred_tomorrow if source == SOURCE_TOMORROW else inputs.e_pred_today
    )
    if not _number(e_pred):
        raise InvalidInput(STATUS_PREDICTION_UNAVAILABLE)
    if not _number(inputs.c_ah):
        raise InvalidInput(STATUS_CAPACITY_UNAVAILABLE)
    if not _number(inputs.u_v):
        raise InvalidInput(STATUS_VOLTAGE_UNAVAILABLE)
    if not _number(inputs.load):
        raise InvalidInput(STATUS_LOAD_UNAVAILABLE)
    assert e_pred is not None
    assert inputs.c_ah is not None
    assert inputs.u_v is not None
    assert inputs.load is not None

    # E_batt = U_V × C_Ah / 1000  [kWh]
    e_batt = inputs.u_v * inputs.c_ah / 1000
    if e_batt <= 0:
        raise InvalidInput(STATUS_INVALID_BATTERY)

    # E_load = L  (kWh), or L / 100 × E_batt  (%)
    e_load = (
        inputs.load / 100 * e_batt
        if inputs.load_unit == LOAD_UNIT_PERCENT
        else inputs.load
    )

    # BA = E_pred − E_load  [kWh]
    ba = e_pred - e_load

    # RBC_raw = 1 − BA / E_batt
    rbc_raw = 1 - ba / e_batt

    # RBCp = min(max(RBC_raw, RBC_min / 100), RBC_max / 100)
    rbcp = min(max(rbc_raw, inputs.rbc_min / 100), inputs.rbc_max / 100)

    # RBC_pct = RBCp × 100, one decimal
    rbc_pct = round(rbcp * 100, 1)

    return Result(
        source=source,
        e_pred=e_pred,
        e_batt=e_batt,
        e_load=e_load,
        ba=ba,
        rbc_raw=rbc_raw,
        rbcp=rbcp,
        rbc_pct=rbc_pct,
    )


def target_value(
    result: Result,
    scale: str,
    step: float | None = None,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    """Return value_k for a target (section 6).

    RBC_pct or RBCp by the scale of the target, rounded to its step and kept
    within its own min…max.
    """
    value = result.rbcp if scale == SCALE_FRACTION else result.rbc_pct
    if step:
        value = round(round(value / step) * step, 10)
    if minimum is not None:
        value = max(value, minimum)
    if maximum is not None:
        value = min(value, maximum)
    return value


def to_percent(value: float, scale: str) -> float:
    """Return a value of a target in %, to compare it with Δ_min."""
    return value * 100 if scale == SCALE_FRACTION else value


def should_write(current_pct: float | None, new_pct: float, min_change: float) -> bool:
    """Return whether to write to a target (section 6).

    Write when the target has no number yet, or when the new value differs
    from it by at least Δ_min percentage points.
    """
    if current_pct is None or not math.isfinite(current_pct):
        return True
    return abs(new_pct - current_pct) >= min_change
