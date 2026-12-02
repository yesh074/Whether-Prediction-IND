"""
forecast_service.py - Orchestrates training and prediction via forecasting.py model.
"""

import logging
from datetime import datetime, timezone

from database import get_db
from services.data_service import get_energy_records
from models import forecasting

logger = logging.getLogger(__name__)


async def train_model(building_id: str | None = None) -> dict:
    """Load MongoDB data and train the forecasting model."""
    records = await get_energy_records(building_id=building_id, limit=100000)
    if not records:
        raise ValueError("No energy data found in MongoDB. Import the CSV first.")

    # Convert datetime objects to strings for pandas
    for r in records:
        if isinstance(r.get("timestamp"), datetime):
            r["timestamp"] = r["timestamp"].isoformat()

    metrics = forecasting.train(records)

    # Persist metrics to MongoDB
    db = get_db()
    metrics_doc = {**metrics, "saved_at": datetime.now(timezone.utc)}
    await db["model_metrics"].insert_one(metrics_doc)

    return metrics


async def get_predictions(
    building_id: str,
    horizon_hours: int = 24,
) -> list[dict]:
    """Generate predictions and store them in MongoDB."""
    # Get last 48 hours of history for lag features
    records = await get_energy_records(building_id=building_id, limit=500)
    if not records:
        raise ValueError(f"No data found for building {building_id}.")

    for r in records:
        if isinstance(r.get("timestamp"), datetime):
            r["timestamp"] = r["timestamp"].isoformat()

    predictions = forecasting.predict(
        building_id=building_id,
        last_records=records,
        horizon_hours=horizon_hours,
    )

    if predictions:
        db = get_db()
        coll = db["forecasts"]
        await coll.insert_many(predictions)

    return predictions


async def get_latest_metrics() -> dict | None:
    db = get_db()
    doc = await db["model_metrics"].find_one({}, {"_id": 0}, sort=[("saved_at", -1)])
    return doc


async def get_stored_forecasts(building_id: str | None = None, limit: int = 200) -> list[dict]:
    db = get_db()
    query: dict = {}
    if building_id and building_id.lower() != "all":
        query["building_id"] = building_id
    cursor = db["forecasts"].find(query, {"_id": 0}).sort("timestamp", 1).limit(limit)
    return await cursor.to_list(length=limit)
