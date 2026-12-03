"""Data coordinator and base entity for Shutters Optimizer."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DAY_END_HOUR,
    CONF_DAY_START_HOUR,
    CONF_FORECAST_SOLAR_ENTRY,
    CONF_INDOOR_TEMPERATURE,
    CONF_SHUTTER_AREA,
    CONF_SHUTTER_RESISTANCE,
    CONF_WEATHER_ENTITY,
    CONF_WINDOW_U_VALUE,
    DEFAULT_DAY_END_HOUR,
    DEFAULT_DAY_START_HOUR,
    DEFAULT_INDOOR_TEMPERATURE,
    DEFAULT_SHUTTER_AREA,
    DEFAULT_SHUTTER_RESISTANCE,
    DEFAULT_WINDOW_U_VALUE,
    DOMAIN,
    FORECAST_DAYS,
    FORECAST_SOLAR_DOMAIN,
    MIN_WINDOW_U_VALUE,
    WEATHER_DOMAIN,
    WEATHER_FORECAST_TYPES,
)

_LOGGER = logging.getLogger(__name__)

type ShuttersConfigEntry = ConfigEntry[ShuttersCoordinator]


@dataclass(slots=True)
class HourlyStep:
    """Thermal figures for one 1-hour step."""

    start: datetime
    end: datetime
    losses_kwh: float  # heat lost through the shuttered area if shutters are open
    gains_kwh: float  # useful solar heat gain through the windows


@dataclass(slots=True)
class ShuttersData:
    """Result of one computation."""

    steps: list[HourlyStep]
    today_losses_kwh: float  # summed over the decision window of today
    today_gains_kwh: float  # summed over the decision window of today

    @property
    def open_recommended(self) -> bool:
        """Open the shutters if solar gains exceed the heat saved by closing."""
        return self.today_gains_kwh > self.today_losses_kwh

    def current_step(self, now: datetime) -> HourlyStep | None:
        """Return the step containing `now` (timezone-aware)."""
        for step in self.steps:
            if step.start <= now < step.end:
                return step
        return None


class ShuttersCoordinator(DataUpdateCoordinator[ShuttersData]):
    """Fetch forecasts and compute thermal losses/gains.

    Refreshes are triggered at the top of every hour from __init__.py,
    so there is no fixed update interval here.
    """

    config_entry: ShuttersConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ShuttersConfigEntry) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=None
        )

    async def _async_update_data(self) -> ShuttersData:
        conf = {**self.config_entry.data, **self.config_entry.options}
        indoor = float(conf.get(CONF_INDOOR_TEMPERATURE, DEFAULT_INDOOR_TEMPERATURE))
        area = float(conf.get(CONF_SHUTTER_AREA, DEFAULT_SHUTTER_AREA))
        resistance = float(
            conf.get(CONF_SHUTTER_RESISTANCE, DEFAULT_SHUTTER_RESISTANCE)
        )
        window_u = max(
            float(conf.get(CONF_WINDOW_U_VALUE, DEFAULT_WINDOW_U_VALUE)),
            MIN_WINDOW_U_VALUE,  # guard against a division by zero
        )
        # Closed shutters add a series resistance (m².K/W) to the bare window:
        # U_closed = 1 / (1/Uw + Rs). The saving is the difference of U-values.
        u_reduction = window_u - 1 / (1 / window_u + resistance)  # W/m²/K

        # Work in UTC for arithmetic so DST changes do not break hour counting.
        today = dt_util.now().date()
        day_start = dt_util.as_utc(dt_util.start_of_local_day(today))
        horizon_end = dt_util.as_utc(
            dt_util.start_of_local_day(today + timedelta(days=FORECAST_DAYS))
        )
        n_hours = int((horizon_end - day_start).total_seconds() // 3600)

        # Decision window of today (local time): [start, end[
        window_start = _local_hour_utc(
            today, int(conf.get(CONF_DAY_START_HOUR, DEFAULT_DAY_START_HOUR))
        )
        window_end = _local_hour_utc(
            today, int(conf.get(CONF_DAY_END_HOUR, DEFAULT_DAY_END_HOUR))
        )

        solar_wh = await self._async_get_solar_wh(
            conf[CONF_FORECAST_SOLAR_ENTRY], day_start, horizon_end, n_hours
        )
        outdoor = await self._async_get_outdoor_forecast(conf[CONF_WEATHER_ENTITY])

        steps: list[HourlyStep] = []
        for i in range(n_hours):
            start = day_start + timedelta(hours=i)
            outdoor_temp = _temperature_at(outdoor, start)
            # Heat saved by closing the shutters over one hour (W * 1 h -> kWh).
            losses_kwh = area * u_reduction * max(0.0, indoor - outdoor_temp) / 1000
            steps.append(
                HourlyStep(
                    start=start,
                    end=start + timedelta(hours=1),
                    losses_kwh=round(losses_kwh, 3),
                    gains_kwh=round(solar_wh[i] / 1000, 3),
                )
            )

        window_steps = [s for s in steps if window_start <= s.start < window_end]
        return ShuttersData(
            steps=steps,
            today_losses_kwh=round(sum(s.losses_kwh for s in window_steps), 3),
            today_gains_kwh=round(sum(s.gains_kwh for s in window_steps), 3),
        )

    async def _async_get_solar_wh(
        self, entry_id: str, start: datetime, end: datetime, n_hours: int
    ) -> list[float]:
        """Return Wh of solar heat gain for each hour of the horizon."""
        try:
            response = await self.hass.services.async_call(
                FORECAST_SOLAR_DOMAIN,
                "get_forecast",
                {
                    "config_entry": entry_id,
                    "start": start.isoformat(),
                    "end": end.isoformat(),
                    "resolution": "hourly",
                },
                blocking=True,
                return_response=True,
            )
        except HomeAssistantError as err:
            raise UpdateFailed(f"Forecast.Solar action failed: {err}") from err

        wh_period = (response or {}).get("wh_period")
        if not wh_period:
            raise UpdateFailed("Forecast.Solar returned no wh_period data")

        buckets = [0.0] * n_hours
        for key, value in wh_period.items():
            timestamp = dt_util.parse_datetime(str(key))
            if timestamp is None or value is None:
                continue
            index = int(
                (dt_util.as_utc(timestamp) - start).total_seconds() // 3600
            )
            if 0 <= index < n_hours:
                buckets[index] += float(value)
        return buckets

    async def _async_get_outdoor_forecast(
        self, entity_id: str
    ) -> list[tuple[datetime, float]]:
        """Return a sorted list of (UTC datetime, temperature) points."""
        last_error: Exception | None = None
        for forecast_type in WEATHER_FORECAST_TYPES:
            try:
                response = await self.hass.services.async_call(
                    WEATHER_DOMAIN,
                    "get_forecasts",
                    {"type": forecast_type},
                    target={"entity_id": entity_id},
                    blocking=True,
                    return_response=True,
                )
            except HomeAssistantError as err:
                # Provider does not support this forecast type, try the next one.
                last_error = err
                continue

            entries = ((response or {}).get(entity_id) or {}).get("forecast") or []
            points: list[tuple[datetime, float]] = []
            for item in entries:
                timestamp = dt_util.parse_datetime(str(item.get("datetime", "")))
                temperature = item.get("temperature")
                if timestamp is None or temperature is None:
                    continue
                low = item.get("templow")
                if low is not None:  # daily / twice_daily: use the mean
                    temperature = (temperature + low) / 2
                points.append((dt_util.as_utc(timestamp), float(temperature)))
            if points:
                return sorted(points)

        raise UpdateFailed(
            f"No usable temperature forecast from {entity_id}: {last_error}"
        )


def _local_hour_utc(day: date, hour: int) -> datetime:
    """Return `hour`:00 local time of `day` as a UTC datetime.

    `hour` may be 24, meaning midnight at the end of the day. Building the
    datetime from local wall-clock time keeps DST changes correct.
    """
    base = dt_util.start_of_local_day(day + timedelta(days=hour // 24))
    return dt_util.as_utc(base.replace(hour=hour % 24))


def _temperature_at(points: list[tuple[datetime, float]], when: datetime) -> float:
    """Step-hold the forecast: last known value at or before `when`.

    Hours before the first forecast point use the first value.
    """
    value = points[0][1]
    for timestamp, temperature in points:
        if timestamp <= when:
            value = temperature
        else:
            break
    return value


class ShuttersEntity(CoordinatorEntity[ShuttersCoordinator]):
    """Base entity attaching everything to one service device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ShuttersCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )
