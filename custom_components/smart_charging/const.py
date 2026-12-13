"""Constants of Smart Charging."""

from typing import Final

DOMAIN: Final = "smart_charging"

# Step "user": the name, the predicted production and the evaluation period
CONF_PRED_TODAY: Final = "pred_today_entity"
CONF_PRED_TOMORROW: Final = "pred_tomorrow_entity"
CONF_PERIOD_START: Final = "period_start"
CONF_PERIOD_END: Final = "period_end"

# Step "battery": each value is a number, or an entity that gives it
CONF_CAPACITY: Final = "battery_capacity"
CONF_CAPACITY_ENTITY: Final = "battery_capacity_entity"
CONF_VOLTAGE: Final = "battery_voltage"
CONF_VOLTAGE_ENTITY: Final = "battery_voltage_entity"
CONF_LOAD: Final = "expected_load"
CONF_LOAD_ENTITY: Final = "expected_load_entity"
CONF_LOAD_UNIT: Final = "expected_load_unit"

# Step "charging": the limits, when to write and where
CONF_CHARGE_MIN: Final = "charge_min"
CONF_CHARGE_MAX: Final = "charge_max"
CONF_MIN_CHANGE: Final = "min_change"
CONF_TARGETS_PERCENT: Final = "targets_percent"
CONF_TARGETS_FRACTION: Final = "targets_fraction"

LOAD_UNIT_KWH: Final = "kwh"
LOAD_UNIT_PERCENT: Final = "percent"

SCALE_PERCENT: Final = "percent"
SCALE_FRACTION: Final = "fraction"

DEFAULT_PERIOD_START: Final = "18:00:00"
DEFAULT_PERIOD_END: Final = "06:00:00"
DEFAULT_CHARGE_MIN: Final = 50.0
DEFAULT_CHARGE_MAX: Final = 97.0
DEFAULT_MIN_CHANGE: Final = 5.0

# Where the predicted production comes from
SOURCE_TODAY: Final = "today"
SOURCE_TOMORROW: Final = "tomorrow"

# States of the status sensor
STATUS_OK: Final = "ok"
STATUS_OUTSIDE_PERIOD: Final = "outside_period"
STATUS_PREDICTION_UNAVAILABLE: Final = "prediction_unavailable"
STATUS_CAPACITY_UNAVAILABLE: Final = "capacity_unavailable"
STATUS_VOLTAGE_UNAVAILABLE: Final = "voltage_unavailable"
STATUS_LOAD_UNAVAILABLE: Final = "load_unavailable"
STATUS_INVALID_BATTERY: Final = "invalid_battery"

STATUSES: Final = [
    STATUS_OK,
    STATUS_OUTSIDE_PERIOD,
    STATUS_PREDICTION_UNAVAILABLE,
    STATUS_CAPACITY_UNAVAILABLE,
    STATUS_VOLTAGE_UNAVAILABLE,
    STATUS_LOAD_UNAVAILABLE,
    STATUS_INVALID_BATTERY,
]

ATTR_SOURCE: Final = "source"
