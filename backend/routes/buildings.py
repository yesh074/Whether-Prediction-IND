"""
routes/buildings.py - GET /api/buildings
"""
from fastapi import APIRouter
from services.data_service import get_buildings

router = APIRouter(prefix="/api/buildings", tags=["buildings"])


@router.get("")
async def list_buildings():
    buildings = await get_buildings()
    return buildings
