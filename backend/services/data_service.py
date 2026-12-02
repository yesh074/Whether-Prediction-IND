"""
data_service.py - MongoDB data access helpers for energy_data collection.
"""

import logging
from datetime import datetime, timezone
from typing import Any

from database import get_db

logger = logging.getLogger(__name__)


async def get_energy_records(
    building_id: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 10000,
) -> list[dict]:
    db = get_db()
    query: dict[str, Any] = {}
    if building_id and building_id.lower() != "all":
        query["building_id"] = building_id
    if start or end:
        ts_filter: dict = {}
        if start:
            ts_filter["$gte"] = start
        if end:
            ts_filter["$lte"] = end
        query["timestamp"] = ts_filter

    cursor = db["energy_data"].find(query, {"_id": 0}).sort("timestamp", 1).limit(limit)
    return await cursor.to_list(length=limit)


async def get_buildings() -> list[str]:
    db = get_db()
    result = await db["energy_data"].distinct("building_id")
    return sorted(result)


async def get_data_summary() -> dict:
    db = get_db()
    coll = db["energy_data"]

    total = await coll.count_documents({})
    buildings = await coll.distinct("building_id")

    pipeline_range = [
        {
            "$group": {
                "_id": None,
                "min_ts": {"$min": "$timestamp"},
                "max_ts": {"$max": "$timestamp"},
                "avg_energy": {"$avg": "$energy_consumption"},
            }
        }
    ]
    agg = await coll.aggregate(pipeline_range).to_list(1)
    date_range = {}
    avg_energy = None
    if agg:
        date_range = {
            "start": agg[0]["min_ts"].isoformat() if agg[0].get("min_ts") else None,
            "end": agg[0]["max_ts"].isoformat() if agg[0].get("max_ts") else None,
        }
        avg_energy = round(agg[0]["avg_energy"], 4) if agg[0].get("avg_energy") else None

    return {
        "total_records": total,
        "total_buildings": len(buildings),
        "buildings": sorted(buildings),
        "date_range": date_range,
        "avg_energy_consumption": avg_energy,
    }


async def get_latest_energy(building_id: str | None = None) -> dict | None:
    db = get_db()
    query: dict = {}
    if building_id and building_id.lower() != "all":
        query["building_id"] = building_id
    doc = await db["energy_data"].find_one(query, {"_id": 0}, sort=[("timestamp", -1)])
    return doc


async def get_today_energy(building_id: str | None = None) -> float:
    db = get_db()
    query: dict = {}
    if building_id and building_id.lower() != "all":
        query["building_id"] = building_id
    # Get the latest date in the dataset
    latest = await db["energy_data"].find_one(query, sort=[("timestamp", -1)])
    if not latest:
        return 0.0
    latest_date = latest["timestamp"].date()
    start_of_day = datetime(latest_date.year, latest_date.month, latest_date.day, tzinfo=timezone.utc)
    end_of_day = datetime(latest_date.year, latest_date.month, latest_date.day, 23, 59, 59, tzinfo=timezone.utc)
    query["timestamp"] = {"$gte": start_of_day, "$lte": end_of_day}

    pipeline = [
        {"$match": query},
        {"$group": {"_id": None, "total": {"$sum": "$energy_consumption"}}},
    ]
    agg = await db["energy_data"].aggregate(pipeline).to_list(1)
    return round(agg[0]["total"], 4) if agg else 0.0


async def get_avg_occupancy(building_id: str | None = None) -> float | None:
    db = get_db()
    query: dict = {}
    if building_id and building_id.lower() != "all":
        query["building_id"] = building_id
    pipeline = [
        {"$match": query},
        {"$group": {"_id": None, "avg": {"$avg": "$occupancy"}}},
    ]
    agg = await db["energy_data"].aggregate(pipeline).to_list(1)
    return round(agg[0]["avg"], 2) if agg and agg[0].get("avg") is not None else None


async def get_active_anomaly_count() -> int:
    db = get_db()
    return await db["anomalies"].count_documents({})
