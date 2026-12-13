"""Smart Charging: how far to charge a battery from the grid overnight.

From the predicted solar production (like Solar Forecast ML) and the expected
load, it calculates the required battery charge in an evaluation period, and
writes it to number entities such as the charge limit of an inverter. Each
config entry is one system: a battery set and its inverter.
"""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .engine import SmartChargingEngine

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

type SmartChargingConfigEntry = ConfigEntry[SmartChargingEngine]


async def async_setup_entry(
    hass: HomeAssistant, entry: SmartChargingConfigEntry
) -> bool:
    """Set up one system."""
    engine = SmartChargingEngine(hass, entry.options)
    entry.runtime_data = engine
    # The entities first, so that they see the first evaluation
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    engine.async_start()
    entry.async_on_unload(engine.async_stop)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: SmartChargingConfigEntry
) -> bool:
    """Unload a system."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
