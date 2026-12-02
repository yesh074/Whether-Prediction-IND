"""
routes/weather.py - India-only Weather Search, Live Data, and ML Prediction API.
"""

import asyncio
import logging
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from pymongo import UpdateOne

from database import get_db
from models.weather_ml import load_weather_bundle, predict_india_weather, train_weather_models
from services.india_locations import (
    get_curated_presets,
    resolve_india_location,
    search_india_locations,
)
from services.open_meteo_service import fetch_india_weather_series

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/weather", tags=["India Weather"])
IST = ZoneInfo("Asia/Kolkata")

HORIZON_HOURS = {
    "24h": 24,
    "3d": 72,
    "7d": 168,
    "14d": 336,
}

TIME_OF_DAY_RANGES = {
    "morning": set(range(6, 12)),
    "afternoon": set(range(12, 18)),
    "evening": set(range(18, 22)),
    "night": {22, 23, 0, 1, 2, 3, 4, 5},
}


class TrainWeatherRequest(BaseModel):
    place: str | None = Field(default="New Delhi", description="Indian city, town, district, or state")
    lat: float | None = Field(default=None, description="Latitude inside India (6.0 to 37.8)")
    lon: float | None = Field(default=None, description="Longitude inside India (68.0 to 97.6)")


class PredictWeatherRequest(BaseModel):
    place: str | None = Field(default="New Delhi", description="Indian city, town, district, or state")
    lat: float | None = Field(default=None, description="Latitude inside India")
    lon: float | None = Field(default=None, description="Longitude inside India")
    horizon: str = Field(default="24h", description="Forecast horizon: 24h, 3d, 7d, 14d")
    target_time: str | None = Field(default=None, description="Specific IST date/time e.g. 2026-12-02T15:00")
    time_of_day: str = Field(default="all", description="Filter: all, morning, afternoon, evening, night")


def _parse_ist_time(raw: str | None) -> datetime | None:
    if not raw or not raw.strip():
        return None
    text = raw.strip().replace(" ", "T")
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(text[:19], fmt)
            if fmt == "%Y-%m-%d":
                dt = dt.replace(hour=12, minute=0)
            return dt.replace(tzinfo=IST)
        except ValueError:
            continue
    raise HTTPException(status_code=400, detail=f"Invalid target_time format '{raw}'. Use YYYY-MM-DDTHH:MM.")


async def _save_location_and_observations(
    location: dict[str, Any],
    weather_data: dict[str, Any],
) -> None:
    try:
        db = get_db()
        now_iso = datetime.now(IST).isoformat()
        await db["weather_locations"].update_one(
            {"location_key": location["location_key"]},
            {
                "$set": {
                    **location,
                    "last_searched_at": now_iso,
                    "latest_weather": weather_data["current"],
                    "source": weather_data["source"],
                }
            },
            upsert=True,
        )

        # Persist recent 240 hourly observations in MongoDB using bulk_write
        recent_obs = weather_data["hourly"][-240:]
        if recent_obs:
            ops = [
                UpdateOne(
                    {"location_key": location["location_key"], "timestamp": rec["timestamp"]},
                    {"$set": {**rec, "location_key": location["location_key"]}},
                    upsert=True,
                )
                for rec in recent_obs
            ]
            await db["weather_observations"].bulk_write(ops, ordered=False)
    except Exception as exc:
        logger.warning("Failed to persist weather observations to MongoDB: %s", exc)


@router.get("/locations")
async def search_locations(
    q: str = Query(default="", description="Search Indian city, place, district, or state"),
    limit: int = Query(default=12, ge=1, le=25),
):
    results = await search_india_locations(q, limit=limit)
    return {"query": q, "country": "India", "count": len(results), "locations": results}


@router.get("/presets")
async def list_presets():
    presets = get_curated_presets()
    return {"country": "India", "count": len(presets), "locations": presets}


@router.get("/current")
async def get_current_weather(
    place: str | None = Query(default="New Delhi"),
    lat: float | None = Query(default=None),
    lon: float | None = Query(default=None),
):
    try:
        location = await resolve_india_location(place=place, lat=lat, lon=lon)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    weather_data = await fetch_india_weather_series(
        location["lat"],
        location["lon"],
        elevation=location.get("elevation", 0.0),
        past_days=7,
        forecast_days=3,
    )
    await _save_location_and_observations(location, weather_data)

    now_str = datetime.now(IST).strftime("%Y-%m-%dT%H:%M")
    hourly = weather_data["hourly"]
    recent_24h = [h for h in hourly if h["timestamp"] <= now_str][-24:]
    upcoming_24h = [h for h in hourly if h["timestamp"] >= now_str][:24]

    return {
        "location": location,
        "source": weather_data["source"],
        "current_ist_time": datetime.now(IST).isoformat(),
        "current": weather_data["current"],
        "recent_24h": recent_24h,
        "upcoming_24h": upcoming_24h,
    }


@router.post("/train")
async def train_location_model(req: TrainWeatherRequest):
    try:
        location = await resolve_india_location(place=req.place, lat=req.lat, lon=req.lon)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    weather_data = await fetch_india_weather_series(
        location["lat"],
        location["lon"],
        elevation=location.get("elevation", 0.0),
        past_days=45,
        forecast_days=7,
    )
    await _save_location_and_observations(location, weather_data)

    try:
        metrics = train_weather_models(location, weather_data["hourly"])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    try:
        db = get_db()
        await db["weather_metrics"].insert_one({**metrics})
    except Exception as exc:
        logger.warning("Failed to save metrics to MongoDB: %s", exc)

    return {
        "status": "trained",
        "location": location,
        "source": weather_data["source"],
        "metrics": metrics,
    }


@router.post("/predict")
async def predict_weather(req: PredictWeatherRequest):
    try:
        location = await resolve_india_location(place=req.place, lat=req.lat, lon=req.lon)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    horizon_hours = HORIZON_HOURS.get(req.horizon, 24)
    target_dt = _parse_ist_time(req.target_time)

    weather_data = await fetch_india_weather_series(
        location["lat"],
        location["lon"],
        elevation=location.get("elevation", 0.0),
        past_days=45,
        forecast_days=7,
    )
    await _save_location_and_observations(location, weather_data)

    # Auto-train if model doesn't exist yet for this Indian place
    had_model = load_weather_bundle(location["location_key"]) is not None
    result = predict_india_weather(
        location,
        weather_data["hourly"],
        horizon_hours=horizon_hours,
        target_dt_ist=target_dt,
    )

    predictions = result["predictions"]
    tod = (req.time_of_day or "all").lower()
    if tod in TIME_OF_DAY_RANGES:
        allowed = TIME_OF_DAY_RANGES[tod]
        filtered_predictions = [p for p in predictions if p["hour"] in allowed]
    else:
        filtered_predictions = predictions

    # Persist forecasts and metrics (if freshly auto-trained) in MongoDB
    try:
        db = get_db()
        if not had_model:
            await db["weather_metrics"].insert_one({**result["metrics"]})
        await db["weather_forecasts"].delete_many({"location_key": location["location_key"]})
        if predictions:
            await db["weather_forecasts"].insert_many([{**p} for p in predictions])
    except Exception as exc:
        logger.warning("Failed to persist forecasts to MongoDB: %s", exc)

    # Last 48h of observed data for continuous chart
    now_str = datetime.now(IST).strftime("%Y-%m-%dT%H:%M")
    historical = [h for h in weather_data["hourly"] if h["timestamp"] <= now_str][-48:]

    return {
        "location": location,
        "source": weather_data["source"],
        "horizon": req.horizon,
        "time_of_day": tod,
        "current_ist_time": datetime.now(IST).isoformat(),
        "current": weather_data["current"],
        "metrics": result["metrics"],
        "historical": historical,
        "predictions": filtered_predictions,
        "all_predictions_count": len(predictions),
        "target_prediction": result["target_prediction"],
    }


@router.get("/history")
async def get_search_history(limit: int = Query(default=15, ge=1, le=50)):
    try:
        db = get_db()
        cursor = (
            db["weather_locations"]
            .find({}, {"_id": 0})
            .sort("last_searched_at", -1)
            .limit(limit)
        )
        items = await cursor.to_list(length=limit)
        return {"count": len(items), "locations": items}
    except Exception as exc:
        logger.warning("Failed to fetch location history: %s", exc)
        return {"count": 0, "locations": []}


@router.get("/metrics")
async def get_weather_metrics(location_key: str | None = Query(default=None)):
    try:
        db = get_db()
        query = {"location_key": location_key} if location_key else {}
        doc = await db["weather_metrics"].find_one(query, {"_id": 0}, sort=[("trained_at", -1)])
        if doc:
            return doc
    except Exception as exc:
        logger.warning("Failed to fetch metrics from MongoDB: %s", exc)

    if location_key:
        bundle = load_weather_bundle(location_key)
        if bundle:
            return bundle["metrics"]
    return {"model": None, "message": "No weather model trained yet."}


@router.get("/compare")
async def compare_major_india_cities():
    """Fetch live weather snapshot for 8 major Indian cities across all regions."""
    city_names = [
        "New Delhi",
        "Mumbai",
        "Bengaluru",
        "Chennai",
        "Kolkata",
        "Hyderabad",
        "Jaipur",
        "Guwahati",
    ]
    presets = {p["name"]: p for p in get_curated_presets()}
    selected = [presets[name] for name in city_names if name in presets]

    async def _fetch_one(loc: dict[str, Any]) -> dict[str, Any]:
        data = await fetch_india_weather_series(
            loc["lat"], loc["lon"], elevation=loc.get("elevation", 0.0), past_days=1, forecast_days=1
        )
        return {
            "location": loc,
            "current": data["current"],
            "source": data["source"],
        }

    snapshots = await asyncio.gather(*[_fetch_one(loc) for loc in selected])
    return {
        "country": "India",
        "current_ist_time": datetime.now(IST).isoformat(),
        "cities": snapshots,
    }
