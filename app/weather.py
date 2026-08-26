import httpx
from fastapi import HTTPException

from app.schemas import OpenMeteoCurrentWeather


async def fetch_weather_from_api(lat: float | None, lon: float | None) -> OpenMeteoCurrentWeather:
    if lat is None or lon is None:
        raise HTTPException(status_code=400, detail="Site does not have valid latitude and longitude coordinates.")

    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true"
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, timeout=5.0)
            response.raise_for_status()
            data = response.json()
            current_data = data.get("current_weather", {})
            # endpoint version 1.0.0 does not return the interval field so I provide a default value if it's missing
            if "interval" not in current_data:
                current_data["interval"] = data.get("current_weather_interval", 900)
            return OpenMeteoCurrentWeather(**current_data)
        except httpx.HTTPError:
            raise HTTPException(status_code=503, detail="Weather service unavailable.")
