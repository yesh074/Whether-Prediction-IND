"""
routes/anomaly.py - Anomaly detection endpoints.
"""
import logging
from fastapi import APIRouter, HTTPException, Query
from services.anomaly_service import (
    run_detection,
    get_stored_anomalies,
    get_anomaly_summary,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/anomalies", tags=["anomalies"])


@router.get("")
async def get_anomalies(
    building_id: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    limit: int = Query(default=500, le=2000),
):
    results = await get_stored_anomalies(
        building_id=building_id, severity=severity, limit=limit
    )
    for r in results:
        for key in ("timestamp", "detected_at"):
            if hasattr(r.get(key), "isoformat"):
                r[key] = r[key].isoformat()
    return results


@router.post("/detect")
async def detect_anomalies(
    building_id: str | None = Query(default=None),
    contamination: float = Query(default=0.05, ge=0.01, le=0.5),
):
    try:
        anomalies = await run_detection(
            building_id=building_id, contamination=contamination
        )
        return {
            "success": True,
            "count": len(anomalies),
            "anomalies": anomalies,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.exception("Anomaly detection error")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/summary")
async def anomaly_summary():
    return await get_anomaly_summary()
