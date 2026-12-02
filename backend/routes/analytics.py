"""
routes/analytics.py - Analytics summary and alert endpoints.
"""
import logging
from fastapi import APIRouter
from services.data_service import (
    get_data_summary,
    get_latest_energy,
    get_today_energy,
    get_avg_occupancy,
    get_active_anomaly_count,
)
from services.forecast_service import get_latest_metrics, get_stored_forecasts
from services.anomaly_service import get_anomaly_summary
from database import get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/analytics", tags=["analytics"])


def _serialize(obj):
    """Recursively serialize datetimes in a dict."""
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialize(v) for v in obj]
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    return obj


@router.get("/summary")
async def analytics_summary(building_id: str | None = None):
    """Full dashboard summary for a building."""
    data_summary = await get_data_summary()
    latest = await get_latest_energy(building_id)
    today_energy = await get_today_energy(building_id)
    avg_occ = await get_avg_occupancy(building_id)
    anomaly_count = await get_active_anomaly_count()
    metrics = await get_latest_metrics()
    anomaly_summary = await get_anomaly_summary()

    # Next predicted energy (first from stored forecasts)
    forecasts = await get_stored_forecasts(building_id=building_id, limit=1)
    predicted_energy = forecasts[0]["predicted_energy"] if forecasts else None

    # Insights
    insights = []
    if latest and today_energy:
        avg_e = data_summary.get("avg_energy_consumption")
        if avg_e and latest.get("energy_consumption", 0) > avg_e * 1.1:
            insights.append("Energy consumption is above the historical average.")
        elif avg_e and latest.get("energy_consumption", 0) < avg_e * 0.9:
            insights.append("Energy consumption is below the historical average.")
    if anomaly_summary["total"] > 0:
        insights.append(f"{anomaly_summary['total']} anomalies detected — possible abnormal energy usage.")
    if predicted_energy and latest:
        avg_e = data_summary.get("avg_energy_consumption")
        if avg_e and predicted_energy > avg_e * 1.05:
            insights.append("Forecasted energy demand is higher than the recent average.")

    return _serialize({
        "data_summary": data_summary,
        "latest_reading": latest,
        "today_energy": today_energy,
        "avg_occupancy": avg_occ,
        "active_anomalies": anomaly_count,
        "predicted_energy": predicted_energy,
        "model_metrics": metrics,
        "anomaly_summary": anomaly_summary,
        "insights": insights,
    })


@router.get("/metrics")
async def performance_metrics():
    metrics = await get_latest_metrics()
    if not metrics:
        return {"message": "Model not trained yet."}
    return _serialize(metrics)


@router.get("/alerts")
async def get_alerts():
    """Return high-severity anomalies as alerts."""
    db = get_db()
    cursor = db["anomalies"].find(
        {"severity": {"$in": ["High", "Medium"]}},
        {"_id": 0},
    ).sort("timestamp", -1).limit(50)
    alerts = await cursor.to_list(50)
    return _serialize(alerts)
