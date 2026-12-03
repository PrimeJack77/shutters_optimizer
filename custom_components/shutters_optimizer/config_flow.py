"""Config flow and options flow for Shutters Optimizer."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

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
    FORECAST_SOLAR_DOMAIN,
    MIN_WINDOW_U_VALUE,
    WEATHER_DOMAIN,
)


def _build_schema(hass: HomeAssistant) -> vol.Schema:
    """Schema shared by the initial config flow and the options flow."""
    forecast_entries = [
        SelectOptionDict(value=entry.entry_id, label=entry.title)
        for entry in hass.config_entries.async_entries(FORECAST_SOLAR_DOMAIN)
    ]
    return vol.Schema(
        {
            vol.Required(CONF_FORECAST_SOLAR_ENTRY): SelectSelector(
                SelectSelectorConfig(
                    options=forecast_entries, mode=SelectSelectorMode.DROPDOWN
                )
            ),
            vol.Required(CONF_WEATHER_ENTITY): EntitySelector(
                EntitySelectorConfig(domain=WEATHER_DOMAIN)
            ),
            vol.Required(
                CONF_INDOOR_TEMPERATURE, default=DEFAULT_INDOOR_TEMPERATURE
            ): NumberSelector(
                NumberSelectorConfig(
                    min=5,
                    max=30,
                    step=0.5,
                    unit_of_measurement="°C",
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_SHUTTER_AREA, default=DEFAULT_SHUTTER_AREA
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0.1,
                    max=100,
                    step=0.1,
                    unit_of_measurement="m²",
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_SHUTTER_RESISTANCE, default=DEFAULT_SHUTTER_RESISTANCE
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0,
                    max=2,
                    step=0.05,
                    unit_of_measurement="m²·K/W",
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_WINDOW_U_VALUE, default=DEFAULT_WINDOW_U_VALUE
            ): NumberSelector(
                NumberSelectorConfig(
                    min=MIN_WINDOW_U_VALUE,
                    max=6,
                    step=0.05,
                    unit_of_measurement="W/m²/K",
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_DAY_START_HOUR, default=DEFAULT_DAY_START_HOUR
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0,
                    max=23,
                    step=1,
                    unit_of_measurement="h",
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_DAY_END_HOUR, default=DEFAULT_DAY_END_HOUR
            ): NumberSelector(
                NumberSelectorConfig(
                    min=1,
                    max=24,
                    step=1,
                    unit_of_measurement="h",
                    mode=NumberSelectorMode.BOX,
                )
            ),
        }
    )


def _validate(user_input: dict[str, Any]) -> dict[str, str]:
    """Return form errors for an inconsistent decision window."""
    if int(user_input[CONF_DAY_END_HOUR]) <= int(user_input[CONF_DAY_START_HOUR]):
        return {"base": "invalid_day_window"}
    return {}


class ShuttersOptimizerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial configuration."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return ShuttersOptimizerOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the user step."""
        if not self.hass.config_entries.async_entries(FORECAST_SOLAR_DOMAIN):
            return self.async_abort(reason="forecast_solar_not_configured")

        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                return self.async_create_entry(
                    title="Shutters optimizer", data=user_input
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                _build_schema(self.hass), user_input or {}
            ),
            errors=errors,
        )


class ShuttersOptimizerOptionsFlow(OptionsFlow):
    """Handle option changes after setup."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate(user_input)
            if not errors:
                return self.async_create_entry(title="", data=user_input)

        current = user_input or {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _build_schema(self.hass), current
            ),
            errors=errors,
        )
