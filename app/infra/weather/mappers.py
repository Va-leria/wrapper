from typing import Any

from app.infra.weather.constants import MET_NO_SYMBOL_LABELS
from app.infra.weather.exceptions import WeatherClientError
from app.infra.weather.models import CurrentWeather, GeocodedLocation


def parse_nominatim_location(payload: Any, original_location: str) -> GeocodedLocation:
    if not isinstance(payload, list) or not payload:
        raise WeatherClientError(f"Could not find weather location: {original_location}")

    first_result = payload[0]
    if not isinstance(first_result, dict):
        raise WeatherClientError("Nominatim returned an invalid location payload")

    address = first_result.get("address")
    country = address.get("country") if isinstance(address, dict) else None

    return GeocodedLocation(
        name=str(first_result.get("name") or first_result.get("display_name") or original_location),
        latitude=float(first_result["lat"]),
        longitude=float(first_result["lon"]),
        country=_optional_str(country),
    )


def parse_met_no_current_weather(
    payload: dict[str, Any],
    location: GeocodedLocation,
) -> CurrentWeather:
    timeseries = _get_timeseries(payload)
    first_entry = timeseries[0]
    if not isinstance(first_entry, dict):
        raise WeatherClientError("MET Norway returned an invalid forecast entry")

    data = first_entry.get("data")
    if not isinstance(data, dict):
        raise WeatherClientError("MET Norway returned no current weather data")

    instant = data.get("instant")
    if not isinstance(instant, dict):
        raise WeatherClientError("MET Norway returned no instant weather data")

    details = instant.get("details")
    if not isinstance(details, dict):
        raise WeatherClientError("MET Norway returned no weather details")

    return CurrentWeather(
        location_name=location.name,
        country=location.country,
        temperature_c=float(details["air_temperature"]),
        apparent_temperature_c=None,
        relative_humidity_percent=_optional_int(details.get("relative_humidity")),
        precipitation_mm=_optional_float(_next_hour_detail(data, "precipitation_amount")),
        wind_speed_kmh=_wind_speed_kmh(details.get("wind_speed")),
        weather_code=None,
        condition_description=_symbol_label(_next_hour_summary(data)),
    )


def _get_timeseries(payload: dict[str, Any]) -> list[Any]:
    properties = payload.get("properties")
    if not isinstance(properties, dict):
        raise WeatherClientError("MET Norway returned no forecast properties")

    timeseries = properties.get("timeseries")
    if not isinstance(timeseries, list) or not timeseries:
        raise WeatherClientError("MET Norway returned no forecast timeseries")

    return timeseries


def _next_hour_detail(data: dict[str, Any], key: str) -> object:
    next_1_hours = data.get("next_1_hours")
    if not isinstance(next_1_hours, dict):
        return None

    details = next_1_hours.get("details")
    if not isinstance(details, dict):
        return None

    return details.get(key)


def _next_hour_summary(data: dict[str, Any]) -> object:
    next_1_hours = data.get("next_1_hours")
    if not isinstance(next_1_hours, dict):
        return None

    summary = next_1_hours.get("summary")
    if not isinstance(summary, dict):
        return None

    return summary.get("symbol_code")


def _symbol_label(value: object) -> str | None:
    if value is None:
        return None

    symbol_code = str(value)
    symbol_name = (
        symbol_code.removesuffix("_day")
        .removesuffix("_night")
        .removesuffix("_polartwilight")
    )
    return MET_NO_SYMBOL_LABELS.get(symbol_name, symbol_name.replace("_", " "))


def _wind_speed_kmh(value: object) -> float | None:
    wind_speed_ms = _optional_float(value)
    if wind_speed_ms is None:
        return None
    return wind_speed_ms * 3.6


def _optional_float(value: object) -> float | None:
    if value is None:
        return None
    return float(value)


def _optional_int(value: object) -> int | None:
    if value is None:
        return None
    return int(value)


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    return str(value)
