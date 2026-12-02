"""
routes/forecast.py - Forecast training and prediction endpoints.
"""
import logging
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from services.forecast_service import (
    train_model,
    get_predictions,
    get_latest_metrics,
    get_stored_forecasts,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/forecast", tags=["forecast"])

HORIZON_MAP = {
    "24h": 24,
    "7d": 7 * 24,
    "30d": 30 * 24,
}


class PredictRequest(BaseModel):
    building_id: str
    horizon: str = "24h"   # "24h" | "7d" | "30d"


@router.get("")
async def get_forecasts(
    building_id: str | None = Query(default=None),
    limit: int = Query(default=200, le=2000),
):
    results = await get_stored_forecasts(building_id=building_id, limit=limit)
    for r in results:
        for key in ("timestamp", "created_at"):
            if hasattr(r.get(key), "isoformat"):
                r[key] = r[key].isoformat()
    return results


@router.post("/train")
async def train_forecast_model(building_id: str | None = Query(default=None)):
    try:
        metrics = await train_model(building_id=building_id)
        return {"success": True, "metrics": metrics}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        logger.exception("Training error")
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/predict")
async def predict_energy(body: PredictRequest):
    horizon_hours = HORIZON_MAP.get(body.horizon, 24)
    try:
        predictions = await get_predictions(
            building_id=body.building_id,
            horizon_hours=horizon_hours,
        )
        return {"success": True, "count": len(predictions), "predictions": predictions}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.exception("Prediction error")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/metrics")
async def forecast_metrics():
    metrics = await get_latest_metrics()
    if not metrics:
        return {"message": "Model not trained yet."}
    for key in ("trained_at", "saved_at"):
        if hasattr(metrics.get(key), "isoformat"):
            metrics[key] = metrics[key].isoformat()
    return metrics
