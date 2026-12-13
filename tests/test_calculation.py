"""Tests of the calculation, as in docs/CALCULATION.md."""

from datetime import time

import pytest

from custom_components.smart_charging.calculation import (
    Inputs,
    InvalidInput,
    calculate,
    in_period,
    prediction_source,
    should_write,
    target_value,
    to_percent,
)
from custom_components.smart_charging.const import (
    LOAD_UNIT_KWH,
    LOAD_UNIT_PERCENT,
    SCALE_FRACTION,
    SCALE_PERCENT,
)

START, END = time(18), time(6)


def inputs(**kwargs) -> Inputs:
    """Return the inputs of the example: 48 V × 100 Ah, 3 kWh predicted, 1.2 kWh load."""
    values = {
        "e_pred_today": 10.0,
        "e_pred_tomorrow": 3.0,
        "c_ah": 100.0,
        "u_v": 48.0,
        "load": 1.2,
        "load_unit": LOAD_UNIT_KWH,
        "rbc_min": 50.0,
        "rbc_max": 97.0,
    }
    return Inputs(**(values | kwargs))


@pytest.mark.parametrize(
    ("t", "expected"),
    [
        (time(17, 59), False),
        (time(18), True),
        (time(23, 59), True),
        (time(0), True),
        (time(5, 59), True),
        (time(6), False),
        (time(12), False),
    ],
)
def test_in_period_over_midnight(t: time, expected: bool) -> None:
    """A period from 18:00 to 06:00 goes on past midnight."""
    assert in_period(t, START, END) is expected


@pytest.mark.parametrize(
    ("t", "expected"),
    [(time(0, 59), False), (time(1), True), (time(5, 59), True), (time(6), False)],
)
def test_in_period_same_day(t: time, expected: bool) -> None:
    """A period from 01:00 to 06:00 stays in one day."""
    assert in_period(t, time(1), END) is expected


def test_prediction_source() -> None:
    """Tomorrow in the evening, today after midnight (section 3)."""
    assert prediction_source(time(20), START, END) == "tomorrow"
    assert prediction_source(time(3), START, END) == "today"
    # A period after midnight only: always today
    assert prediction_source(time(3), time(1), END) == "today"


def test_example() -> None:
    """The example of the document: 62.5 %."""
    result = calculate(inputs(), "tomorrow")
    assert result.e_pred == 3.0
    assert result.e_batt == pytest.approx(4.8)
    assert result.e_load == pytest.approx(1.2)
    assert result.ba == pytest.approx(1.8)
    assert result.rbc_raw == pytest.approx(0.625)
    assert result.rbcp == pytest.approx(0.625)
    assert result.rbc_pct == 62.5


def test_today_used_after_midnight() -> None:
    """E_pred is the prediction for today: 10 kWh fills the battery, so 50 %."""
    result = calculate(inputs(), "today")
    assert result.e_pred == 10.0
    assert result.rbc_raw < 0.5
    assert result.rbc_pct == 50.0


def test_load_in_percent() -> None:
    """25 % of 4.8 kWh is 1.2 kWh, as in the example."""
    result = calculate(inputs(load=25.0, load_unit=LOAD_UNIT_PERCENT), "tomorrow")
    assert result.e_load == pytest.approx(1.2)
    assert result.rbc_pct == 62.5


def test_load_above_prediction() -> None:
    """BA < 0: the maximum charge."""
    result = calculate(inputs(e_pred_tomorrow=0.5), "tomorrow")
    assert result.ba == pytest.approx(-0.7)
    assert result.rbc_raw > 1
    assert result.rbc_pct == 97.0


@pytest.mark.parametrize(
    ("kwargs", "reason"),
    [
        ({"e_pred_tomorrow": None}, "prediction_unavailable"),
        ({"e_pred_tomorrow": float("nan")}, "prediction_unavailable"),
        ({"c_ah": None}, "capacity_unavailable"),
        ({"u_v": None}, "voltage_unavailable"),
        ({"load": None}, "load_unavailable"),
        ({"u_v": 0.0}, "invalid_battery"),
    ],
)
def test_invalid_input(kwargs: dict, reason: str) -> None:
    """A missing input gives its reason."""
    with pytest.raises(InvalidInput) as err:
        calculate(inputs(**kwargs), "tomorrow")
    assert err.value.reason == reason


def test_target_value() -> None:
    """The value of a target: its scale, step and limits (section 6)."""
    result = calculate(inputs(), "tomorrow")
    assert target_value(result, SCALE_PERCENT) == 62.5
    assert target_value(result, SCALE_PERCENT, step=5) == 60
    assert target_value(result, SCALE_FRACTION) == pytest.approx(0.625)
    assert target_value(result, SCALE_FRACTION, step=0.05) == pytest.approx(0.6)
    assert target_value(result, SCALE_PERCENT, maximum=60) == 60
    assert target_value(result, SCALE_PERCENT, minimum=70) == 70


def test_should_write() -> None:
    """Write from Δ_min percentage points on, or when the target has no number."""
    assert should_write(None, 62.5, 5)
    assert should_write(80, 62.5, 5)
    assert should_write(67.5, 62.5, 5)
    assert not should_write(65, 62.5, 5)
    assert to_percent(0.6, SCALE_FRACTION) == pytest.approx(60)
    assert to_percent(60, SCALE_PERCENT) == 60
