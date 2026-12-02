"""
anomaly_service.py - Orchestrates anomaly detection via anomaly_detection.py model.
"""

import logging
from datetime import datetime, timezone

from database import get_db
from services.data_service import get_energy_records
from models import anomaly_detection

logger = logging.getLogger(__name__)


async def run_detection(
    building_id: str | None = None,
    contamination: float = 0.05,
) -> list[dict]:
    """Run Isolation Forest on MongoDB data and store results."""
    records = await get_energy_records(building_id=building_id, limit=100000)
    if not records:
        raise ValueError("No energy data found in MongoDB.")

    for r in records:
        if isinstance(r.get("timestamp"), datetime):
            r["timestamp"] = r["timestamp"].isoformat()

    anomalies = anomaly_detection.detect(records, contamination=contamination)

    if anomalies:
        db = get_db()
        coll = db["anomalies"]
        # Clear old anomalies for this building before inserting new
        query: dict = {}
        if building_id and building_id.lower() != "all":
            query["building_id"] = building_id
        await coll.delete_many(query)
        await coll.insert_many(anomalies)

    return anomalies


async def get_stored_anomalies(
    building_id: str | None = None,
    severity: str | None = None,
    limit: int = 500,
) -> list[dict]:
    db = get_db()
    query: dict = {}
    if building_id and building_id.lower() != "all":
        query["building_id"] = building_id
    if severity:
        query["severity"] = severity
    cursor = db["anomalies"].find(query, {"_id": 0}).sort("timestamp", -1).limit(limit)
    return await cursor.to_list(length=limit)


async def get_anomaly_summary() -> dict:
    db = get_db()
    total = await db["anomalies"].count_documents({})
    high = await db["anomalies"].count_documents({"severity": "High"})
    medium = await db["anomalies"].count_documents({"severity": "Medium"})
    low = await db["anomalies"].count_documents({"severity": "Low"})
    return {
        "total": total,
        "high": high,
        "medium": medium,
        "low": low,
    }
