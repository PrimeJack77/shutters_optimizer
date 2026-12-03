# Shutters Optimizer

<img src="custom_components/shutters_optimizer/brand/icon@2x.png" width="96" align="right" alt="Shutters Optimizer icon">

Home Assistant custom integration that tells you whether to keep your shutters
open or closed during the day to minimise heating consumption.

## Installation (HACS)

1. In HACS, open the menu (⋮) → **Custom repositories**.
2. Add this repository URL, with category **Integration**.
3. Search for **Shutters Optimizer**, download it, then restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration → Shutters Optimizer**.

## How it works

Every hour (at hh:00:10) the integration:

1. Calls `forecast_solar.get_forecast` (hourly resolution) to get the solar
   thermal gains in Wh. Your Forecast.Solar entry must use a 90° declination
   and a peak power of `area × solar factor × 1000`, so the energy returned is
   already the heat entering through the windows.
2. Calls `weather.get_forecasts` (`hourly`, falling back to `twice_daily` then
   `daily`) to get the outdoor temperature.
3. Computes, for each hour, the heat saved by closing the shutters:
   `area × (Uw − 1/(1/Uw + Rs)) × max(0, indoor − outdoor) / 1000` (kWh),
   where `Uw` is the U-value of the bare window and `Rs` the additional thermal
   resistance of the closed shutters.
4. Compares the totals over the configured decision window of the current day
   (default 08:00–18:00 local time, end excluded): shutters should be **open**
   if solar gains > heat saved by closing them.

## Configuration

All values can be changed later via **Configure** on the integration card.

| Option | Default |
| --- | --- |
| Forecast.Solar integration | – |
| Weather integration | – |
| Average indoor temperature (°C) | 19 |
| Shutter area (m²) | 1 |
| Shutter thermal resistance Rs (m²·K/W) | 0.3 |
| Window U-value Uw (W/m²/K) | 1.4 |
| Decision window start (hour) | 8 |
| Decision window end (hour) | 18 |

## Entities

| Entity | Description |
| --- | --- |
| `binary_sensor.*_shutters_should_be_open` | `on` = open the shutters, `off` = keep them closed. Attributes: `today_losses_kwh`, `today_gains_kwh` (summed over the decision window). |
| `sensor.*_thermal_losses_shutters_open` | Heat loss (kWh) for the current hour. Attribute `forecast_kwh`: list of `start_time`, `end_time`, `kwh` (1 h steps, today and tomorrow, whole days). |
| `sensor.*_solar_thermal_gains` | Solar heat gain (kWh) for the current hour, same `forecast_kwh` attribute. |

## Notes

- Outdoor temperatures are assumed to be in °C.
- The weather forecast is held constant between points and beyond its horizon.
- Closed shutters add their resistance in series to the window: the heat saved is the
  difference between the bare-window and the shuttered-window losses.
