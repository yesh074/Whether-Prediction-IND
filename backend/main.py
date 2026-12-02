"""
main.py - FastAPI application entry point for India Weather Intelligence & ML Prediction.
"""

import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import close_db, ensure_indexes, verify_connection
from routes import weather

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(message)s")
logger = logging.getLogger(__name__)

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting India Weather Intelligence API...")
    connected = await verify_connection()
    if connected:
        await ensure_indexes()
        logger.info("MongoDB ready.")
    else:
        logger.warning("MongoDB not reachable — running with live/file fallback.")
    yield
    await close_db()
    logger.info("Application shutdown.")


app = FastAPI(
    title="India Weather Intelligence & ML Prediction API",
    version="2.0.0",
    description="India-only weather prediction with place, location, and IST time search.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL, "http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(weather.router)


@app.get("/api/health")
async def health_check():
    mongo_ok = await verify_connection()
    return {
        "status": "ok",
        "mongodb": "connected" if mongo_ok else "disconnected",
        "api": "running",
        "scope": "India Weather Prediction",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
