"""
import_csv.py - Standalone script AND importable function.
Reads smart_building_energy_data.csv from the data/ folder (or project root),
validates, cleans and upserts records into MongoDB energy_data collection.
"""

import os
import sys
import logging
import asyncio
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
from pymongo import MongoClient, UpdateOne, errors as mongo_errors
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "smart_building_energy")
CSV_FILENAME = "smart_building_energy_data.csv"

# ------------------------------------------------------------------
# Column mapping: tolerant aliases → canonical name
# ------------------------------------------------------------------
COLUMN_ALIASES = {
    "timestamp": ["timestamp", "time", "date", "datetime", "Timestamp"],
    "building_id": ["building_id", "building", "Building_ID", "BuildingID", "bid"],
    "energy_consumption": [
        "energy_consumption",
        "energy",
        "Energy",
        "energy_kwh",
        "Energy Consumption",
        "consumption",
    ],
    "temperature": ["temperature", "temp", "Temperature", "temp_c"],
    "humidity": ["humidity", "Humidity", "humidity_pct"],
    "occupancy": ["occupancy", "Occupancy", "occupants"],
    "weather_condition": [
        "weather_condition",
        "weather",
        "Weather",
        "Weather Condition",
        "condition",
    ],
}

REQUIRED_COLUMNS = ["timestamp", "building_id", "energy_consumption"]


def find_csv() -> Path:
    """Search for the CSV in data/ and project root."""
    search_dirs = [
        Path(__file__).parent.parent / "data",
        Path(__file__).parent.parent,
        Path(__file__).parent / "data",
        Path(__file__).parent,
        Path.cwd() / "data",
        Path.cwd(),
    ]
    for d in search_dirs:
        candidate = d / CSV_FILENAME
        if candidate.exists():
            logger.info("CSV found at: %s", candidate)
            return candidate
    raise FileNotFoundError(
        f"Cannot find {CSV_FILENAME}. Searched: {[str(d) for d in search_dirs]}"
    )


def map_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Rename columns to canonical names using the alias map."""
    rename_map = {}
    actual_cols_lower = {c.lower().strip(): c for c in df.columns}
    for canonical, aliases in COLUMN_ALIASES.items():
        if canonical in df.columns:
            continue  # already correct
        for alias in aliases:
            if alias in df.columns:
                rename_map[alias] = canonical
                break
            # case-insensitive fallback
            if alias.lower().strip() in actual_cols_lower:
                orig = actual_cols_lower[alias.lower().strip()]
                if orig not in rename_map:
                    rename_map[orig] = canonical
                break
    if rename_map:
        logger.info("Column mapping applied: %s", rename_map)
    return df.rename(columns=rename_map)


def load_and_validate_csv(csv_path: Path) -> tuple[pd.DataFrame, dict]:
    """Load CSV, map columns, clean data. Returns (clean_df, stats)."""
    stats = {
        "csv_path": str(csv_path),
        "total_csv_records": 0,
        "valid_records": 0,
        "invalid_records": 0,
        "duplicate_records": 0,
        "missing_values": 0,
        "columns_detected": [],
        "buildings_found": [],
        "date_range": {},
    }

    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    stats["total_csv_records"] = len(df)
    stats["columns_detected"] = list(df.columns)
    logger.info("Raw CSV shape: %s × %s", *df.shape)
    logger.info("Raw columns: %s", df.columns.tolist())

    df = map_columns(df)

    # Check required columns
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        raise ValueError(f"CSV is missing required columns: {missing_cols}")

    # Count missing values BEFORE cleaning
    stats["missing_values"] = int(df.isnull().sum().sum())

    # Drop rows where required columns are null
    before = len(df)
    df = df.dropna(subset=REQUIRED_COLUMNS)
    stats["invalid_records"] += before - len(df)

    # Parse timestamp
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    invalid_ts = df["timestamp"].isnull().sum()
    if invalid_ts:
        logger.warning("%d rows have unparseable timestamps — dropping.", invalid_ts)
        stats["invalid_records"] += int(invalid_ts)
        df = df.dropna(subset=["timestamp"])

    # Convert numeric columns
    numeric_cols = ["energy_consumption", "temperature", "humidity", "occupancy"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Drop rows where energy_consumption is null after coercion
    before = len(df)
    df = df.dropna(subset=["energy_consumption"])
    stats["invalid_records"] += before - len(df)

    # Fill remaining numeric NaNs with column mean
    for col in ["temperature", "humidity", "occupancy"]:
        if col in df.columns and df[col].isnull().any():
            df[col] = df[col].fillna(df[col].mean())

    # Fill weather_condition nulls
    if "weather_condition" in df.columns:
        df["weather_condition"] = df["weather_condition"].fillna("Unknown")

    # Remove duplicate rows
    before = len(df)
    df = df.drop_duplicates(subset=["building_id", "timestamp"])
    stats["duplicate_records"] = before - len(df)

    stats["valid_records"] = len(df)
    stats["buildings_found"] = sorted(df["building_id"].unique().tolist())

    if not df.empty:
        stats["date_range"] = {
            "start": df["timestamp"].min().isoformat(),
            "end": df["timestamp"].max().isoformat(),
        }

    logger.info(
        "Validation complete — valid: %d, invalid: %d, duplicates: %d",
        stats["valid_records"],
        stats["invalid_records"],
        stats["duplicate_records"],
    )
    return df, stats


def import_to_mongodb(df: pd.DataFrame, stats: dict) -> dict:
    """Upsert clean records into MongoDB. Returns updated stats."""
    try:
        client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        logger.info("MongoDB connected: %s", MONGODB_URI)
    except Exception as exc:
        raise ConnectionError(f"Cannot connect to MongoDB: {exc}") from exc

    db = client[DATABASE_NAME]
    collection = db["energy_data"]

    # Ensure indexes
    collection.create_index("building_id")
    collection.create_index("timestamp")
    try:
        collection.create_index(
            [("building_id", 1), ("timestamp", 1)],
            unique=True,
            name="unique_building_ts",
        )
    except mongo_errors.OperationFailure:
        pass  # index already exists

    # Build upsert operations
    operations = []
    for _, row in df.iterrows():
        doc = {}
        for col in df.columns:
            val = row[col]
            if col == "timestamp":
                # Store as UTC-aware datetime
                doc["timestamp"] = val.to_pydatetime().replace(tzinfo=timezone.utc)
            elif hasattr(val, "item"):
                doc[col] = val.item()
            else:
                doc[col] = val
        doc["imported_at"] = datetime.now(timezone.utc)

        filter_q = {
            "building_id": doc["building_id"],
            "timestamp": doc["timestamp"],
        }
        operations.append(UpdateOne(filter_q, {"$set": doc}, upsert=True))

    imported = 0
    skipped = 0
    if operations:
        result = collection.bulk_write(operations, ordered=False)
        imported = result.upserted_count + result.modified_count
        skipped = len(operations) - imported

    # Upsert building documents
    buildings_coll = db["buildings"]
    for bid in stats["buildings_found"]:
        buildings_coll.update_one(
            {"building_id": bid},
            {"$set": {"building_id": bid, "updated_at": datetime.now(timezone.utc)}},
            upsert=True,
        )

    client.close()

    stats["records_imported"] = imported
    stats["records_skipped"] = skipped
    logger.info("Import complete — imported: %d, skipped (already exist): %d", imported, skipped)
    return stats


def run_import() -> dict:
    """Full pipeline: find CSV → validate → import → return stats."""
    csv_path = find_csv()
    df, stats = load_and_validate_csv(csv_path)
    stats = import_to_mongodb(df, stats)
    return stats


if __name__ == "__main__":
    try:
        result = run_import()
        print("\n=== IMPORT RESULTS ===")
        for k, v in result.items():
            print(f"  {k}: {v}")
    except Exception as e:
        logger.error("Import failed: %s", e)
        sys.exit(1)
