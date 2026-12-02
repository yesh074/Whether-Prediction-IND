"""
database.py - MongoDB connection manager using Motor (async) for India Weather ML.
"""

import os
import logging
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "india_weather_ml")

_client: AsyncIOMotorClient | None = None


def get_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(
            MONGODB_URI,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000,
        )
    return _client


def get_db():
    return get_client()[DATABASE_NAME]


async def verify_connection() -> bool:
    """Ping MongoDB and return True if reachable."""
    try:
        client = get_client()
        await client.admin.command("ping")
        return True
    except Exception as exc:
        logger.error("MongoDB connection failed: %s", exc)
        return False


async def close_db():
    global _client
    if _client is not None:
        _client.close()
        _client = None
        logger.info("MongoDB connection closed.")


async def ensure_indexes():
    """Create indexes on India weather collections."""
    db = get_db()
    await db["weather_locations"].create_index("location_key", unique=True)
    await db["weather_locations"].create_index("last_searched_at")
    await db["weather_observations"].create_index(
        [("location_key", 1), ("timestamp", 1)], unique=True, name="unique_loc_ts"
    )
    await db["weather_forecasts"].create_index([("location_key", 1), ("timestamp", 1)])
    await db["weather_metrics"].create_index([("location_key", 1), ("trained_at", -1)])
    logger.info("MongoDB indexes ensured for India Weather ML.")
