"""Sensor platform for Shutters Optimizer."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import ATTR_FORECAST_KWH
from .coordinator import (
    ShuttersConfigEntry,
    ShuttersCoordinator,
    ShuttersEntity,
)


@dataclass(frozen=True, kw_only=True)
class ShuttersSensorDescription(SensorEntityDescription):
    """Describe a sensor reading one field of HourlyStep."""

    step_attr: str


SENSORS: tuple[ShuttersSensorDescription, ...] = (
    ShuttersSensorDescription(
        key="thermal_losses",
        translation_key="thermal_losses",
        step_attr="losses_kwh",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=3,
    ),
    ShuttersSensorDescription(
        key="solar_gains",
        translation_key="solar_gains",
        step_attr="gains_kwh",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=3,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ShuttersConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(ShuttersSensor(coordinator, desc) for desc in SENSORS)


class ShuttersSensor(ShuttersEntity, SensorEntity):
    """Thermal energy of the current hourly step, with the full forecast as attribute."""

    entity_description: ShuttersSensorDescription
    # The forecast list is large and not useful in the recorder history.
    _unrecorded_attributes = frozenset({ATTR_FORECAST_KWH})

    def __init__(
        self, coordinator: ShuttersCoordinator, description: ShuttersSensorDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        """Value for the current hourly step."""
        step = self.coordinator.data.current_step(dt_util.utcnow())
        if step is None:
            return None
        return getattr(step, self.entity_description.step_attr)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Hourly forecast list: start_time, end_time and kWh."""
        attr = self.entity_description.step_attr
        return {
            ATTR_FORECAST_KWH: [
                {
                    "start_time": dt_util.as_local(step.start).isoformat(),
                    "end_time": dt_util.as_local(step.end).isoformat(),
                    "kwh": getattr(step, attr),
                }
                for step in self.coordinator.data.steps
            ]
        }
