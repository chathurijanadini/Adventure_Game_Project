from __future__ import annotations



from dataclasses import dataclass
from typing import Optional

import os

import requests


OPENWEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"

OPENWEATHER_FALLBACK_KEY = "5fc3c0f300663bd11d3b46aa850158af"


@dataclass
class WeatherInfo:
    city: str
    description: str
    temperature_c: float
    icon_code: str


class OpenWeatherClient:
    """
    Thin client around the OpenWeather REST API.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        session: Optional[requests.Session] = None,
        timeout: float = 10.0,
    ) -> None:
        self.api_key = api_key or os.getenv("OPENWEATHER_API_KEY", "")
        if not self.api_key:
            self.api_key = self._load_key_from_file()
        if not self.api_key and OPENWEATHER_FALLBACK_KEY:
            self.api_key = OPENWEATHER_FALLBACK_KEY
        self._session = session or requests.Session()
        self.timeout = timeout
        self.last_error: str = ""

    def _load_key_from_file(self) -> str:
        """
        Fallback for environments where setting env vars is inconvenient (e.g. PowerShell).

        If `openweather_key.txt` exists in the project root, reads the first line.
        """
        try:
            base_dir = os.path.dirname(os.path.dirname(__file__))
            path = os.path.join(base_dir, "openweather_key.txt")
            if not os.path.exists(path):
                return ""
            with open(path, "r", encoding="utf-8") as f:
                return f.readline().strip()
        except Exception:
            return ""

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def fetch_weather_for_city(self, city: str) -> Optional[WeatherInfo]:
        """
        Fetch current weather; returns None if configuration or network fails.
        When returning None, an explanation is stored in `last_error`.
        """
        if not self.is_configured():
            self.last_error = "Missing OpenWeather API key (OPENWEATHER_API_KEY)."
            return None

        params = {
            "q": city,
            "appid": self.api_key,
            "units": "metric",
        }
        try:
            resp = self._session.get(
                OPENWEATHER_URL, params=params, timeout=self.timeout
            )
            resp.raise_for_status()
            data = resp.json()
        except requests.HTTPError as e:
            status = getattr(e.response, "status_code", None)
            if status == 401:
                self.last_error = "OpenWeather rejected the API key (401)."
            elif status == 404:
                self.last_error = f"City not found: {city!r}."
            else:
                self.last_error = f"OpenWeather HTTP error ({status})."
            return None
        except Exception:
            self.last_error = "Network error while calling OpenWeather."
            return None

        try:
            weather = data["weather"][0]
            main = data["main"]
            info = WeatherInfo(
                city=data.get("name") or city,
                description=str(weather.get("description", "")).title(),
                temperature_c=float(main.get("temp")),
                icon_code=str(weather.get("icon", "")),
            )
            self.last_error = ""
            return info
        except Exception:
            self.last_error = "Unexpected OpenWeather response format."
            return None

