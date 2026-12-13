"""Binary sensor of Watt Planner: whether the evaluation period is on."""

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WattPlannerConfigEntry
from .entity import WattPlannerEntity

IN_PERIOD = BinarySensorEntityDescription(
    key="in_period",
    translation_key="in_period",
    entity_category=EntityCategory.DIAGNOSTIC,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: WattPlannerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the binary sensor of a system."""
    async_add_entities([InPeriodBinarySensor(entry, IN_PERIOD)])


class InPeriodBinarySensor(WattPlannerEntity, BinarySensorEntity):
    """On in the evaluation period, when the required charge is calculated."""

    @property
    def is_on(self) -> bool:
        """Return whether the evaluation period is on."""
        return self.engine.in_period
