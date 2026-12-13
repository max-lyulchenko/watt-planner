"""Config flow of Smart Charging: one entry per system (battery set + inverter)."""

from collections.abc import Mapping
from typing import Any, cast

try:  # Home Assistant 2026.x replaced voluptuous with probatio
    import probatio as vol
except ImportError:  # pragma: no cover
    import voluptuous as vol

from homeassistant.const import (
    CONF_NAME,
    PERCENTAGE,
    UnitOfElectricPotential,
)
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.schema_config_entry_flow import (
    SchemaCommonFlowHandler,
    SchemaConfigFlowHandler,
    SchemaFlowError,
    SchemaFlowFormStep,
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
    DOMAIN,
    LOAD_UNIT_KWH,
    LOAD_UNIT_PERCENT,
)

_VALUE_DOMAINS = ["sensor", "number", "input_number"]
_TARGET_DOMAINS = ["number", "input_number"]


def _entity(*, multiple: bool = False) -> selector.EntitySelector:
    return selector.EntitySelector(
        selector.EntitySelectorConfig(
            domain=_TARGET_DOMAINS if multiple else _VALUE_DOMAINS,
            multiple=multiple,
        )
    )


def _box(unit: str | None = None) -> selector.NumberSelector:
    config = selector.NumberSelectorConfig(
        min=0, step="any", mode=selector.NumberSelectorMode.BOX
    )
    if unit:
        config["unit_of_measurement"] = unit
    return selector.NumberSelector(config)


def _percent(step: float = 1) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0,
            max=100,
            step=step,
            mode=selector.NumberSelectorMode.BOX,
            unit_of_measurement=PERCENTAGE,
        )
    )


# The predicted production and the evaluation period
PREDICTION_SCHEMA = {
    vol.Required(CONF_PRED_TOMORROW): _entity(),
    vol.Required(CONF_PRED_TODAY): _entity(),
    vol.Required(
        CONF_PERIOD_START, default=DEFAULT_PERIOD_START
    ): selector.TimeSelector(),
    vol.Required(CONF_PERIOD_END, default=DEFAULT_PERIOD_END): selector.TimeSelector(),
}

# The battery and the expected load: a number, or an entity that wins over it
BATTERY_SCHEMA = {
    vol.Optional(CONF_CAPACITY): _box("Ah"),
    vol.Optional(CONF_CAPACITY_ENTITY): _entity(),
    vol.Optional(CONF_VOLTAGE): _box(UnitOfElectricPotential.VOLT),
    vol.Optional(CONF_VOLTAGE_ENTITY): _entity(),
    vol.Required(CONF_LOAD_UNIT, default=LOAD_UNIT_KWH): selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=[LOAD_UNIT_KWH, LOAD_UNIT_PERCENT],
            translation_key=CONF_LOAD_UNIT,
            mode=selector.SelectSelectorMode.LIST,
        )
    ),
    vol.Optional(CONF_LOAD): _box(),
    vol.Optional(CONF_LOAD_ENTITY): _entity(),
}

# The limits of the charge, and the targets it is written to
CHARGING_SCHEMA = {
    vol.Required(CONF_CHARGE_MIN, default=DEFAULT_CHARGE_MIN): _percent(),
    vol.Required(CONF_CHARGE_MAX, default=DEFAULT_CHARGE_MAX): _percent(),
    vol.Required(CONF_MIN_CHANGE, default=DEFAULT_MIN_CHANGE): _percent(0.5),
    vol.Optional(CONF_TARGETS_PERCENT): _entity(multiple=True),
    vol.Optional(CONF_TARGETS_FRACTION): _entity(multiple=True),
}


async def _validate_prediction(
    handler: SchemaCommonFlowHandler, user_input: dict[str, Any]
) -> dict[str, Any]:
    """The period needs a start and an end that differ."""
    if user_input[CONF_PERIOD_START] == user_input[CONF_PERIOD_END]:
        raise SchemaFlowError("same_start_end")
    if user_input[CONF_PRED_TODAY] == user_input[CONF_PRED_TOMORROW]:
        raise SchemaFlowError("same_prediction")
    return user_input


async def _validate_battery(
    handler: SchemaCommonFlowHandler, user_input: dict[str, Any]
) -> dict[str, Any]:
    """Each value needs a number or an entity."""
    for key, entity_key, error in (
        (CONF_CAPACITY, CONF_CAPACITY_ENTITY, "no_capacity"),
        (CONF_VOLTAGE, CONF_VOLTAGE_ENTITY, "no_voltage"),
        (CONF_LOAD, CONF_LOAD_ENTITY, "no_load"),
    ):
        if user_input.get(key) is None and not user_input.get(entity_key):
            raise SchemaFlowError(error)
    for key, error in ((CONF_CAPACITY, "no_capacity"), (CONF_VOLTAGE, "no_voltage")):
        if (
            user_input.get(key) is not None
            and not user_input.get(f"{key}_entity")
            and user_input[key] <= 0
        ):
            raise SchemaFlowError(error)
    return user_input


async def _validate_charging(
    handler: SchemaCommonFlowHandler, user_input: dict[str, Any]
) -> dict[str, Any]:
    """The minimum charge must be below the maximum; a target only once."""
    if user_input[CONF_CHARGE_MIN] >= user_input[CONF_CHARGE_MAX]:
        raise SchemaFlowError("min_max_charge")
    percent = set(user_input.get(CONF_TARGETS_PERCENT, []))
    if percent & set(user_input.get(CONF_TARGETS_FRACTION, [])):
        raise SchemaFlowError("same_target")
    return user_input


CONFIG_FLOW = {
    "user": SchemaFlowFormStep(
        vol.Schema(
            {vol.Required(CONF_NAME): selector.TextSelector(), **PREDICTION_SCHEMA}
        ),
        validate_user_input=_validate_prediction,
        next_step="battery",
    ),
    "battery": SchemaFlowFormStep(
        vol.Schema(BATTERY_SCHEMA),
        validate_user_input=_validate_battery,
        next_step="charging",
    ),
    "charging": SchemaFlowFormStep(
        vol.Schema(CHARGING_SCHEMA), validate_user_input=_validate_charging
    ),
}

OPTIONS_FLOW = {
    "init": SchemaFlowFormStep(
        vol.Schema(PREDICTION_SCHEMA),
        validate_user_input=_validate_prediction,
        next_step="battery",
    ),
    "battery": SchemaFlowFormStep(
        vol.Schema(BATTERY_SCHEMA),
        validate_user_input=_validate_battery,
        next_step="charging",
    ),
    "charging": SchemaFlowFormStep(
        vol.Schema(CHARGING_SCHEMA), validate_user_input=_validate_charging
    ),
}


class ConfigFlowHandler(SchemaConfigFlowHandler, domain=DOMAIN):
    """Handle the config and options flows."""

    config_flow = CONFIG_FLOW
    options_flow = OPTIONS_FLOW
    options_flow_reloads = True

    @callback
    def async_config_entry_title(self, options: Mapping[str, Any]) -> str:
        """Return the title of the entry: the name of the system."""
        return cast(str, options[CONF_NAME])
