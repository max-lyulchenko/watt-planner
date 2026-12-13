"""Sensors of Smart Charging: the required charge and how it was found."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import SmartChargingConfigEntry
from .calculation import Result
from .const import ATTR_SOURCE, STATUSES
from .entity import SmartChargingEntity


@dataclass(frozen=True, kw_only=True)
class SmartChargingSensorDescription(SensorEntityDescription):
    """A sensor of a value of the result."""

    value_fn: Callable[[Result], float | str]
    attributes_fn: Callable[[Result], dict[str, Any]] | None = None


def _energy(key: str, value_fn: Callable[[Result], float], **kwargs: Any):
    return SmartChargingSensorDescription(
        key=key,
        translation_key=key,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        device_class=SensorDeviceClass.ENERGY,
        suggested_display_precision=2,
        value_fn=value_fn,
        **kwargs,
    )


SENSORS: tuple[SmartChargingSensorDescription, ...] = (
    # RBC_pct
    SmartChargingSensorDescription(
        key="required_charge",
        translation_key="required_charge",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda result: result.rbc_pct,
    ),
    # RBCp
    SmartChargingSensorDescription(
        key="required_charge_fraction",
        translation_key="required_charge_fraction",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
        value_fn=lambda result: round(result.rbcp, 4),
    ),
    # BA; it can be negative, so no energy device class
    SmartChargingSensorDescription(
        key="battery_available",
        translation_key="battery_available",
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        value_fn=lambda result: round(result.ba, 3),
    ),
    # E_pred
    _energy(
        "predicted_production",
        lambda result: round(result.e_pred, 3),
        attributes_fn=lambda result: {ATTR_SOURCE: result.source},
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    # E_batt
    _energy(
        "battery_energy",
        lambda result: round(result.e_batt, 3),
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    # E_load
    _energy(
        "expected_load",
        lambda result: round(result.e_load, 3),
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmartChargingConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the sensors of a system."""
    async_add_entities(
        [SmartChargingSensor(entry, description) for description in SENSORS]
        + [SmartChargingStatusSensor(entry)]
    )


class SmartChargingSensor(SmartChargingEntity, RestoreSensor):
    """A value of the last calculation; kept outside the period and restored."""

    entity_description: SmartChargingSensorDescription

    def __init__(
        self,
        entry: SmartChargingConfigEntry,
        description: SmartChargingSensorDescription,
    ) -> None:
        """Set up the sensor."""
        super().__init__(entry, description)
        self._restored_attributes: dict[str, Any] = {}

    async def async_added_to_hass(self) -> None:
        """Restore the last value, until there is a calculation."""
        await super().async_added_to_hass()
        if (data := await self.async_get_last_sensor_data()) is not None:
            self._attr_native_value = data.native_value
        if (state := await self.async_get_last_state()) is not None and (
            source := state.attributes.get(ATTR_SOURCE)
        ):
            self._restored_attributes = {ATTR_SOURCE: source}
        self._update_from_engine()

    def _handle_update(self) -> None:
        self._update_from_engine()
        self.async_write_ha_state()

    def _update_from_engine(self) -> None:
        if (result := self.engine.result) is None:
            return
        description = self.entity_description
        self._attr_native_value = description.value_fn(result)
        if description.attributes_fn:
            self._restored_attributes = description.attributes_fn(result)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return which prediction was used, for the predicted production."""
        if self.entity_description.attributes_fn is None:
            return None
        return self._restored_attributes or None


class SmartChargingStatusSensor(SmartChargingEntity, SensorEntity):
    """Ok, outside the period, or why the calculation was skipped."""

    def __init__(self, entry: SmartChargingConfigEntry) -> None:
        """Set up the sensor."""
        super().__init__(
            entry,
            SensorEntityDescription(
                key="status",
                translation_key="status",
                device_class=SensorDeviceClass.ENUM,
                options=STATUSES,
                entity_category=EntityCategory.DIAGNOSTIC,
            ),
        )

    @property
    def native_value(self) -> str:
        """Return the status of the last evaluation."""
        return self.engine.status
