"""
forecasting.py - Random Forest time-series forecasting model.
Uses data from MongoDB energy_data collection.
Chronological train/test split — NO random shuffling.
"""

import logging
import pickle
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

logger = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).parent.parent / "ml_models"
MODEL_DIR.mkdir(exist_ok=True)
MODEL_PATH = MODEL_DIR / "forecasting_model.pkl"
ENCODER_PATH = MODEL_DIR / "weather_encoder.pkl"

WEATHER_MAP: dict[str, int] = {}


def _encode_weather(series: pd.Series) -> tuple[pd.Series, dict]:
    """Label-encode weather_condition consistently."""
    global WEATHER_MAP
    if not WEATHER_MAP:
        unique_vals = sorted(series.dropna().unique())
        WEATHER_MAP = {v: i for i, v in enumerate(unique_vals)}
    return series.map(lambda x: WEATHER_MAP.get(str(x), -1)), WEATHER_MAP


def _build_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Engineer features from the actual dataset columns.
    Expected columns: timestamp, building_id, energy_consumption,
                      temperature, humidity, occupancy, weather_condition
    """
    df = df.copy()
    df = df.sort_values("timestamp").reset_index(drop=True)

    # Time features
    df["hour"] = df["timestamp"].dt.hour
    df["day"] = df["timestamp"].dt.day
    df["day_of_week"] = df["timestamp"].dt.dayofweek
    df["month"] = df["timestamp"].dt.month
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)

    # Building ID encoding
    df["building_enc"] = df["building_id"].astype("category").cat.codes

    # Weather encoding
    if "weather_condition" in df.columns:
        df["weather_enc"], _ = _encode_weather(df["weather_condition"])
    else:
        df["weather_enc"] = 0

    # Per-building lag & rolling features (avoids cross-building leakage)
    df = df.sort_values(["building_id", "timestamp"]).reset_index(drop=True)
    df["energy_lag_1"] = df.groupby("building_id")["energy_consumption"].shift(1)
    df["energy_lag_2"] = df.groupby("building_id")["energy_consumption"].shift(2)
    df["energy_lag_24"] = df.groupby("building_id")["energy_consumption"].shift(24)
    df["energy_rolling_mean_3"] = (
        df.groupby("building_id")["energy_consumption"]
        .transform(lambda x: x.shift(1).rolling(3, min_periods=1).mean())
    )
    df["energy_rolling_mean_24"] = (
        df.groupby("building_id")["energy_consumption"]
        .transform(lambda x: x.shift(1).rolling(24, min_periods=1).mean())
    )

    return df


def _feature_columns(df: pd.DataFrame) -> list[str]:
    """Return the ordered list of feature columns actually present."""
    candidates = [
        "hour", "day", "day_of_week", "month", "is_weekend",
        "building_enc", "weather_enc",
        "temperature", "humidity", "occupancy",
        "energy_lag_1", "energy_lag_2", "energy_lag_24",
        "energy_rolling_mean_3", "energy_rolling_mean_24",
    ]
    return [c for c in candidates if c in df.columns]


def train(records: list[dict]) -> dict:
    """
    Train the Random Forest model on records from MongoDB.
    Returns metrics dict.
    """
    if not records:
        raise ValueError("No records provided for training.")

    df = pd.DataFrame(records)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp", "energy_consumption"])
    df = df.sort_values("timestamp").reset_index(drop=True)

    logger.info("Training on %d records across %d buildings.",
                len(df), df["building_id"].nunique())

    df = _build_features(df)
    feature_cols = _feature_columns(df)

    # Drop rows with NaN features (from lag creation at the start)
    df = df.dropna(subset=feature_cols + ["energy_consumption"])

    # Chronological split (80/20)
    split_idx = int(len(df) * 0.80)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:]

    if len(train_df) < 10 or len(test_df) < 5:
        raise ValueError("Dataset too small for train/test split.")

    X_train = train_df[feature_cols]
    y_train = train_df["energy_consumption"]
    X_test = test_df[feature_cols]
    y_test = test_df["energy_consumption"]

    model = RandomForestRegressor(
        n_estimators=200,
        max_depth=None,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)

    mae = float(mean_absolute_error(y_test, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    r2 = float(r2_score(y_test, y_pred))
    # MAPE — avoid division by zero
    mask = y_test != 0
    mape = float(np.mean(np.abs((y_test[mask] - y_pred[mask]) / y_test[mask])) * 100) if mask.any() else None

    metrics = {
        "model": "Random Forest",
        "training_records": int(len(train_df)),
        "testing_records": int(len(test_df)),
        "feature_columns": feature_cols,
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4),
        "mape": round(mape, 4) if mape is not None else None,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }

    # Persist model and encoder
    with open(MODEL_PATH, "wb") as f:
        pickle.dump({"model": model, "feature_cols": feature_cols}, f)
    with open(ENCODER_PATH, "wb") as f:
        pickle.dump(WEATHER_MAP, f)

    logger.info("Model saved to %s", MODEL_PATH)
    logger.info("Metrics — MAE: %.4f, RMSE: %.4f, R²: %.4f, MAPE: %s",
                mae, rmse, r2, mape)
    return metrics


def load_model() -> tuple[RandomForestRegressor, list[str]]:
    if not MODEL_PATH.exists():
        raise FileNotFoundError("Model not trained yet. Call /api/forecast/train first.")
    with open(MODEL_PATH, "rb") as f:
        bundle = pickle.load(f)
    if ENCODER_PATH.exists():
        global WEATHER_MAP
        with open(ENCODER_PATH, "rb") as f:
            WEATHER_MAP = pickle.load(f)
    return bundle["model"], bundle["feature_cols"]


def predict(
    building_id: str,
    last_records: list[dict],
    horizon_hours: int,
    base_ts: datetime | None = None,
) -> list[dict]:
    """
    Generate `horizon_hours` future predictions for `building_id`.
    `last_records` should be recent history (≥ 24 rows) for lag features.
    """
    model, feature_cols = load_model()

    history = pd.DataFrame(last_records)
    history["timestamp"] = pd.to_datetime(history["timestamp"], utc=True, errors="coerce")
    history = history.sort_values("timestamp").reset_index(drop=True)

    if base_ts is None:
        base_ts = history["timestamp"].max()

    predictions = []
    # We extend the history row-by-row to build lag features
    full_df = history.copy()

    for i in range(1, horizon_hours + 1):
        future_ts = base_ts + pd.Timedelta(hours=i)
        row = {
            "timestamp": future_ts,
            "building_id": building_id,
            # Use mean of last 24 rows for context features
            "temperature": full_df["temperature"].iloc[-24:].mean() if "temperature" in full_df.columns else 20.0,
            "humidity": full_df["humidity"].iloc[-24:].mean() if "humidity" in full_df.columns else 50.0,
            "occupancy": full_df["occupancy"].iloc[-24:].mean() if "occupancy" in full_df.columns else 0.0,
            "weather_condition": full_df["weather_condition"].iloc[-1] if "weather_condition" in full_df.columns else "Unknown",
            "energy_consumption": np.nan,  # to be predicted
        }
        full_df = pd.concat([full_df, pd.DataFrame([row])], ignore_index=True)
        full_df = _build_features(full_df)

        last_row = full_df.iloc[[-1]]
        # Ensure all feature columns are present
        x = last_row[[c for c in feature_cols if c in last_row.columns]]
        x = x.reindex(columns=feature_cols, fill_value=0)

        pred_val = float(model.predict(x)[0])
        # Fill back predicted energy so next lag uses it
        full_df.at[full_df.index[-1], "energy_consumption"] = pred_val

        predictions.append({
            "building_id": building_id,
            "timestamp": future_ts.isoformat(),
            "predicted_energy": round(pred_val, 4),
            "model_name": "Random Forest",
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

    return predictions
