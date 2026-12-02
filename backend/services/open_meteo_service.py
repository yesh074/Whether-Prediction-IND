"""
open_meteo_service.py - Fetch live, historical, and reference weather data for India (Asia/Kolkata).
"""

import logging
import math
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import httpx

logger = logging.getLogger(__name__)
IST = ZoneInfo("Asia/Kolkata")

WMO_CODE_MAP: dict[int, tuple[str, str]] = {
    0: ("Clear Sky", "clear"),
    1: ("Mainly Clear", "clear"),
    2: ("Partly Cloudy", "cloudy"),
    3: ("Overcast", "cloudy"),
    45: ("Foggy", "fog"),
    48: ("Dense Fog", "fog"),
    51: ("Light Drizzle", "rain"),
    53: ("Moderate Drizzle", "rain"),
    55: ("Dense Drizzle", "rain"),
    61: ("Light Rain", "rain"),
    63: ("Moderate Rain", "rain"),
    65: ("Heavy Rain", "rain"),
    71: ("Light Snow", "snow"),
    73: ("Moderate Snow", "snow"),
    75: ("Heavy Snow", "snow"),
    80: ("Rain Showers", "rain"),
    81: ("Moderate Showers", "rain"),
    82: ("Heavy Showers", "rain"),
    95: ("Thunderstorm", "storm"),
    96: ("Thunderstorm & Hail", "storm"),
    99: ("Severe Thunderstorm", "storm"),
}


def decode_wmo(code: int | float | None) -> tuple[str, str]:
    if code is None:
        return ("Partly Cloudy", "cloudy")
    return WMO_CODE_MAP.get(int(code), ("Partly Cloudy", "cloudy"))


def classify_weather_condition(
    temp_c: float,
    humidity: float,
    precipitation: float,
    wind_speed: float,
    cloud_cover: float | None = None,
) -> tuple[str, str]:
    """Derive a clean weather condition label and icon key from predicted parameters."""
    if precipitation >= 7.5 or (precipitation >= 3.0 and wind_speed >= 25.0):
        return ("Thunderstorm", "storm")
    if precipitation >= 3.0:
        return ("Heavy Rain", "rain")
    if precipitation >= 0.4:
        return ("Light Rain", "rain")
    if humidity >= 92.0 and temp_c <= 18.0 and wind_speed < 8.0:
        return ("Foggy / Mist", "fog")
    if cloud_cover is not None:
        if cloud_cover >= 75:
            return ("Overcast", "cloudy")
        if cloud_cover >= 35:
            return ("Partly Cloudy", "cloudy")
    elif humidity >= 75:
        return ("Partly Cloudy", "cloudy")
    if temp_c >= 37.0 and humidity < 40.0:
        return ("Hot & Sunny", "clear")
    return ("Clear Sky", "clear")


def _generate_india_climatology_series(
    lat: float,
    lon: float,
    elevation: float,
    past_days: int = 45,
    forecast_days: int = 7,
) -> dict[str, Any]:
    """
    Fallback climatology generator calibrated to Indian latitude, longitude, elevation, and season.
    Used only if Open-Meteo network call is unavailable.
    """
    now_ist = datetime.now(IST).replace(minute=0, second=0, microsecond=0)
    start_dt = now_ist - timedelta(days=past_days)
    total_hours = (past_days + forecast_days) * 24

    # Base annual mean temp decreases with latitude & elevation
    base_temp = 31.0 - max(0.0, (lat - 10.0) * 0.35) - (elevation / 1000.0) * 6.2
    # Monsoon factor (June-Sept)
    records: list[dict[str, Any]] = []
    for i in range(total_hours):
        dt = start_dt + timedelta(hours=i)
        doy = dt.timetuple().tm_yday
        hour = dt.hour
        seasonal = -7.5 * math.cos(2 * math.pi * (doy - 15) / 365.0) * (0.4 + (lat - 8.0) / 30.0)
        diurnal = 5.5 * math.sin(2 * math.pi * (hour - 9) / 24.0)
        temp = round(base_temp + seasonal + diurnal, 2)

        monsoon_peak = math.exp(-((doy - 205) / 45.0) ** 2)
        coastal_bonus = 18.0 if (lon < 76.5 and lat < 21.0) or (lon > 79.5 and lat < 22.0) else 5.0
        humidity = round(
            min(96.0, max(22.0, 46.0 + monsoon_peak * 35.0 + coastal_bonus - diurnal * 2.2)),
            1,
        )
        precip = round(max(0.0, (monsoon_peak * 2.2 + (humidity - 75.0) * 0.06)) if humidity > 72 else 0.0, 2)
        wind = round(max(2.0, 9.5 + 4.0 * math.sin(2 * math.pi * (hour - 11) / 24.0) + monsoon_peak * 6.0), 1)
        pressure = round(1013.0 - (elevation * 0.11) - monsoon_peak * 6.0, 1)
        cloud = round(min(100.0, max(5.0, humidity * 0.9 - 15.0)), 0)
        cond, icon = classify_weather_condition(temp, humidity, precip, wind, cloud)
        records.append(
            {
                "timestamp": dt.strftime("%Y-%m-%dT%H:%M"),
                "temperature": temp,
                "humidity": humidity,
                "precipitation": precip,
                "wind_speed": wind,
                "surface_pressure": pressure,
                "cloud_cover": cloud,
                "weather_code": 0,
                "weather_condition": cond,
                "icon": icon,
            }
        )

    current = min(records, key=lambda r: abs((datetime.strptime(r["timestamp"], "%Y-%m-%dT%H:%M").replace(tzinfo=IST) - now_ist).total_seconds()))
    return {
        "source": "fallback_climatology",
        "timezone": "Asia/Kolkata",
        "current": current,
        "hourly": records,
    }


async def fetch_india_weather_series(
    lat: float,
    lon: float,
    elevation: float = 0.0,
    past_days: int = 45,
    forecast_days: int = 7,
) -> dict[str, Any]:
    """
    Fetch historical + forecast hourly weather from Open-Meteo for an Indian coordinate in IST.
    """
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(
            [
                "temperature_2m",
                "relative_humidity_2m",
                "precipitation",
                "wind_speed_10m",
                "surface_pressure",
                "cloud_cover",
                "weather_code",
            ]
        ),
        "current": ",".join(
            [
                "temperature_2m",
                "relative_humidity_2m",
                "precipitation",
                "wind_speed_10m",
                "surface_pressure",
                "cloud_cover",
                "weather_code",
            ]
        ),
        "past_days": past_days,
        "forecast_days": forecast_days,
        "timezone": "Asia/Kolkata",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

        hourly = data.get("hourly") or {}
        times = hourly.get("time") or []
        temps = hourly.get("temperature_2m") or []
        hums = hourly.get("relative_humidity_2m") or []
        precs = hourly.get("precipitation") or []
        winds = hourly.get("wind_speed_10m") or []
        press = hourly.get("surface_pressure") or []
        clouds = hourly.get("cloud_cover") or []
        codes = hourly.get("weather_code") or []

        records: list[dict[str, Any]] = []
        for idx, ts in enumerate(times):
            t = temps[idx] if idx < len(temps) and temps[idx] is not None else None
            h = hums[idx] if idx < len(hums) and hums[idx] is not None else None
            if t is None or h is None:
                continue
            p = float(precs[idx]) if idx < len(precs) and precs[idx] is not None else 0.0
            w = float(winds[idx]) if idx < len(winds) and winds[idx] is not None else 8.0
            sp = float(press[idx]) if idx < len(press) and press[idx] is not None else 1012.0
            cc = float(clouds[idx]) if idx < len(clouds) and clouds[idx] is not None else 25.0
            wc = int(codes[idx]) if idx < len(codes) and codes[idx] is not None else 0
            cond, icon = decode_wmo(wc)
            records.append(
                {
                    "timestamp": ts,
                    "temperature": round(float(t), 2),
                    "humidity": round(float(h), 1),
                    "precipitation": round(p, 2),
                    "wind_speed": round(w, 1),
                    "surface_pressure": round(sp, 1),
                    "cloud_cover": round(cc, 0),
                    "weather_code": wc,
                    "weather_condition": cond,
                    "icon": icon,
                }
            )

        if not records:
            raise ValueError("Empty hourly records from Open-Meteo")

        cur = data.get("current") or {}
        cur_wc = cur.get("weather_code", 0)
        cur_cond, cur_icon = decode_wmo(cur_wc)
        current_payload = {
            "timestamp": cur.get("time") or datetime.now(IST).strftime("%Y-%m-%dT%H:%M"),
            "temperature": round(float(cur.get("temperature_2m", records[-1]["temperature"])), 2),
            "humidity": round(float(cur.get("relative_humidity_2m", records[-1]["humidity"])), 1),
            "precipitation": round(float(cur.get("precipitation", 0.0)), 2),
            "wind_speed": round(float(cur.get("wind_speed_10m", records[-1]["wind_speed"])), 1),
            "surface_pressure": round(float(cur.get("surface_pressure", 1012.0)), 1),
            "cloud_cover": round(float(cur.get("cloud_cover", 20.0)), 0),
            "weather_code": int(cur_wc or 0),
            "weather_condition": cur_cond,
            "icon": cur_icon,
        }

        return {
            "source": "open_meteo",
            "timezone": "Asia/Kolkata",
            "elevation": float(data.get("elevation", elevation)),
            "current": current_payload,
            "hourly": records,
        }
    except Exception as exc:
        logger.warning("Open-Meteo weather fetch failed (%s), using India climatology fallback.", exc)
        return _generate_india_climatology_series(lat, lon, elevation, past_days, forecast_days)
