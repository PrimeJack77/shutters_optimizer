"""The Shutters Optimizer integration."""
from __future__ import annotations

from datetime import datetime

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_change

from .coordinator import ShuttersConfigEntry, ShuttersCoordinator

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ShuttersConfigEntry) -> bool:
    """Set up Shutters Optimizer from a config entry."""
    coordinator = ShuttersCoordinator(hass, entry)
    # Raises ConfigEntryNotReady (automatic retry) if the forecasts are not ready yet.
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    async def _hourly_refresh(_now: datetime) -> None:
        await coordinator.async_refresh()

    # Recompute at the top of every hour so "current step" states stay aligned.
    entry.async_on_unload(
        async_track_time_change(hass, _hourly_refresh, minute=0, second=10)
    )
    # Reload when options change.
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ShuttersConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload_entry(hass: HomeAssistant, entry: ShuttersConfigEntry) -> None:
    """Reload the entry after an options update."""
    await hass.config_entries.async_reload(entry.entry_id)
