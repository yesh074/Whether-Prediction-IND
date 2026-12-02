"""
routes/energy.py - Energy data endpoints including CSV import.
"""
import logging
from fastapi import APIRouter, HTTPException, Query
from import_csv import run_import
from services.data_service import get_energy_records, get_data_summary

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/energy", tags=["energy"])


@router.post("/import")
async def import_energy_data():
    """Trigger CSV import into MongoDB."""
    try:
        stats = run_import()
        return {
            "success": True,
            "message": "CSV data imported successfully.",
            "stats": stats,
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ConnectionError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.exception("Import error")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("")
async def get_energy(
    building_id: str | None = Query(default=None),
    limit: int = Query(default=500, le=10000),
):
    records = await get_energy_records(building_id=building_id, limit=limit)
    # Serialize datetime objects
    for r in records:
        if hasattr(r.get("timestamp"), "isoformat"):
            r["timestamp"] = r["timestamp"].isoformat()
        if hasattr(r.get("imported_at"), "isoformat"):
            r["imported_at"] = r["imported_at"].isoformat()
    return records


@router.get("/summary")
async def energy_summary():
    summary = await get_data_summary()
    return summary
