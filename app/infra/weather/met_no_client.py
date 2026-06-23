from typing import Any

import httpx

from app.infra.weather.constants import MET_NO_LOCATIONFORECAST_URL, NOMINATIM_SEARCH_URL
from app.infra.weather.exceptions import WeatherClientError
from app.infra.weather.mappers import parse_met_no_current_weather, parse_nominatim_location
from app.infra.weather.models import CurrentWeather, GeocodedLocation


class MetNoWeatherClient:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def get_current_weather(self, location: str) -> CurrentWeather:
        geocoded_location = await self._geocode(location)
        forecast_payload = await self._forecast(
            latitude=geocoded_location.latitude,
            longitude=geocoded_location.longitude,
        )
        return parse_met_no_current_weather(forecast_payload, geocoded_location)

    async def close(self) -> None:
        await self._client.aclose()

    async def _geocode(self, location: str) -> GeocodedLocation:
        payload = await self._get_json(
            NOMINATIM_SEARCH_URL,
            params={
                "q": location,
                "format": "jsonv2",
                "limit": 1,
                "addressdetails": 1,
                "accept-language": "en",
            },
            error_message="Nominatim geocoding request failed",
        )
        return parse_nominatim_location(payload, original_location=location)

    async def _forecast(self, *, latitude: float, longitude: float) -> dict[str, Any]:
        payload = await self._get_json(
            MET_NO_LOCATIONFORECAST_URL,
            params={"lat": round(latitude, 4), "lon": round(longitude, 4)},
            error_message="MET Norway forecast request failed",
        )
        if not isinstance(payload, dict):
            raise WeatherClientError("MET Norway returned an invalid JSON payload")
        return payload

    async def _get_json(
        self,
        url: str,
        *,
        params: dict[str, object],
        error_message: str,
    ) -> Any:
        try:
            response = await self._client.get(url, params=params)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise WeatherClientError(error_message) from exc

        return response.json()
