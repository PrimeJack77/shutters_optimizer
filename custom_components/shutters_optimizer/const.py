"""Constants for the Shutters Optimizer integration."""
from __future__ import annotations

DOMAIN = "shutters_optimizer"

FORECAST_SOLAR_DOMAIN = "forecast_solar"
WEATHER_DOMAIN = "weather"

CONF_FORECAST_SOLAR_ENTRY = "forecast_solar_entry"
CONF_WEATHER_ENTITY = "weather_entity"
CONF_INDOOR_TEMPERATURE = "indoor_temperature"
CONF_SHUTTER_AREA = "shutter_area"
CONF_SHUTTER_RESISTANCE = "shutter_resistance"
CONF_DAY_START_HOUR = "day_start_hour"
CONF_DAY_END_HOUR = "day_end_hour"

DEFAULT_INDOOR_TEMPERATURE = 19.0  # °C
DEFAULT_SHUTTER_AREA = 1.0  # m²
DEFAULT_SHUTTER_RESISTANCE = 0.3  # m².K/W
DEFAULT_DAY_START_HOUR = 8  # local time, included
DEFAULT_DAY_END_HOUR = 18  # local time, excluded

# Lower bound for the shutter resistance, to avoid a division by zero.
MIN_SHUTTER_RESISTANCE = 0.05  # m².K/W

# Number of local days covered by the forecast attributes (today + tomorrow).
# The open/closed decision only uses the decision window of today.
FORECAST_DAYS = 2

# Weather forecast types tried in order of preference.
WEATHER_FORECAST_TYPES = ("hourly", "twice_daily", "daily")

ATTR_FORECAST_KWH = "forecast_kwh"
ATTR_TODAY_LOSSES_KWH = "today_losses_kwh"
ATTR_TODAY_GAINS_KWH = "today_gains_kwh"
