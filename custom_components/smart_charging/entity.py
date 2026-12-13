"""The base of the entities of Smart Charging."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription

from .const import DOMAIN
from .engine import SmartChargingEngine


class SmartChargingEntity(Entity):
    """An entity of one system, updated after each evaluation."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        entry: ConfigEntry[SmartChargingEngine],
        description: EntityDescription,
    ) -> None:
        """Name the entity after the system."""
        self.engine = entry.runtime_data
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Follow the evaluations of the engine."""
        await super().async_added_to_hass()
        self.async_on_remove(self.engine.async_add_listener(self._handle_update))

    def _handle_update(self) -> None:
        self.async_write_ha_state()
