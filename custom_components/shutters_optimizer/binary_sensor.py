"""Binary sensor platform for Shutters Optimizer."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ATTR_TODAY_GAINS_KWH, ATTR_TODAY_LOSSES_KWH
from .coordinator import ShuttersConfigEntry, ShuttersCoordinator, ShuttersEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ShuttersConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensor."""
    async_add_entities([ShuttersOpenBinarySensor(entry.runtime_data)])


class ShuttersOpenBinarySensor(ShuttersEntity, BinarySensorEntity):
    """On when shutters should be open today, off when they should stay closed."""

    def __init__(self, coordinator: ShuttersCoordinator) -> None:
        super().__init__(coordinator, "shutters_open")

    @property
    def is_on(self) -> bool:
        """True if solar gains exceed the heat saved by closing, over the window."""
        return self.coordinator.data.open_recommended

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the totals (over the decision window) used for the decision."""
        data = self.coordinator.data
        return {
            ATTR_TODAY_LOSSES_KWH: data.today_losses_kwh,
            ATTR_TODAY_GAINS_KWH: data.today_gains_kwh,
        }
