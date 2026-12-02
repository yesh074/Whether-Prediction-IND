"""
weather_ml.py - Random Forest ML forecasting for India hourly weather.
Predicts temperature (°C), humidity (%), wind speed (km/h), precipitation (mm), and cloud cover (%).
Supports chronological 80/20 validation, multi-horizon rollout, and exact target date/time prediction.
"""

import logging
import math
import os
import pickle
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from services.open_meteo_service import classify_weather_condition

logger = logging.getLogger(__name__)
IST = ZoneInfo("Asia/Kolkata")

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "ml_models")
os.makedirs(MODEL_DIR, exist_ok=True)

TARGETS = ["temperature", "humidity", "wind_speed", "precipitation", "cloud_cover"]

FEATURE_COLS = [
    "hour_sin",
    "hour_cos",
    "doy_sin",
    "doy_cos",
    "month",
    "temp_lag1",
    "temp_lag2",
    "temp_lag3",
    "temp_lag24",
    "temp_roll3",
    "temp_roll24",
    "hum_lag1",
    "hum_lag2",
    "hum_lag24",
    "hum_roll3",
    "hum_roll24",
    "wind_lag1",
    "wind_lag24",
    "wind_roll24",
    "precip_lag1",
    "precip_lag2",
    "cloud_lag1",
    "cloud_lag24",
]


def _model_path(location_key: str) -> str:
    safe = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in location_key)
    return os.path.join(MODEL_DIR, f"weather_{safe}.pkl")


def _build_dataframe(hourly_records: list[dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame(hourly_records).copy()
    df["dt"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("dt").drop_duplicates(subset=["dt"]).reset_index(drop=True)
    return df


def _engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    feat = df.copy()
    hour = feat["dt"].dt.hour.astype(float)
    doy = feat["dt"].dt.dayofyear.astype(float)

    feat["hour_sin"] = np.sin(2 * np.pi * hour / 24.0)
    feat["hour_cos"] = np.cos(2 * np.pi * hour / 24.0)
    feat["doy_sin"] = np.sin(2 * np.pi * doy / 365.0)
    feat["doy_cos"] = np.cos(2 * np.pi * doy / 365.0)
    feat["month"] = feat["dt"].dt.month.astype(float)

    feat["temp_lag1"] = feat["temperature"].shift(1)
    feat["temp_lag2"] = feat["temperature"].shift(2)
    feat["temp_lag3"] = feat["temperature"].shift(3)
    feat["temp_lag24"] = feat["temperature"].shift(24)
    feat["temp_roll3"] = feat["temperature"].shift(1).rolling(3, min_periods=1).mean()
    feat["temp_roll24"] = feat["temperature"].shift(1).rolling(24, min_periods=1).mean()

    feat["hum_lag1"] = feat["humidity"].shift(1)
    feat["hum_lag2"] = feat["humidity"].shift(2)
    feat["hum_lag24"] = feat["humidity"].shift(24)
    feat["hum_roll3"] = feat["humidity"].shift(1).rolling(3, min_periods=1).mean()
    feat["hum_roll24"] = feat["humidity"].shift(1).rolling(24, min_periods=1).mean()

    feat["wind_lag1"] = feat["wind_speed"].shift(1)
    feat["wind_lag24"] = feat["wind_speed"].shift(24)
    feat["wind_roll24"] = feat["wind_speed"].shift(1).rolling(24, min_periods=1).mean()

    feat["precip_lag1"] = feat["precipitation"].shift(1)
    feat["precip_lag2"] = feat["precipitation"].shift(2)
    feat["cloud_lag1"] = feat["cloud_cover"].shift(1)
    feat["cloud_lag24"] = feat["cloud_cover"].shift(24)

    return feat.dropna(subset=FEATURE_COLS + TARGETS).reset_index(drop=True)


def _compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(math.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred)) if len(np.unique(y_true)) > 1 else 1.0
    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "r2": round(max(-1.0, min(1.0, r2)), 4),
    }


def train_weather_models(
    location: dict[str, Any],
    hourly_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Train Random Forest weather models on historical Indian hourly data up to current IST time.
    Uses chronological 80/20 split (no data leakage).
    """
    now_ist = datetime.now(IST).replace(tzinfo=None, minute=0, second=0, microsecond=0)
    df_all = _build_dataframe(hourly_records)
    df_hist = df_all[df_all["dt"] <= now_ist].reset_index(drop=True)
    if len(df_hist) < 72:
        df_hist = df_all.reset_index(drop=True)

    df_feat = _engineer_features(df_hist)
    if len(df_feat) < 40:
        raise ValueError("Not enough historical weather records to train ML forecasting models.")

    split_idx = int(len(df_feat) * 0.8)
    X_train = df_feat[FEATURE_COLS].iloc[:split_idx].to_numpy(dtype=np.float32)
    X_test = df_feat[FEATURE_COLS].iloc[split_idx:].to_numpy(dtype=np.float32)

    models: dict[str, RandomForestRegressor] = {}
    target_metrics: dict[str, dict[str, float]] = {}

    for target in TARGETS:
        y_train = df_feat[target].iloc[:split_idx].to_numpy(dtype=np.float32)
        y_test = df_feat[target].iloc[split_idx:].to_numpy(dtype=np.float32)

        rf = RandomForestRegressor(
            n_estimators=65,
            max_depth=12,
            min_samples_leaf=2,
            random_state=42,
            n_jobs=1,
        )
        rf.fit(X_train, y_train)
        preds = rf.predict(X_test)
        target_metrics[target] = _compute_metrics(y_test, preds)
        models[target] = rf

    # Feature importance from temperature model
    importances = [
        {"feature": col, "importance": round(float(imp), 4)}
        for col, imp in zip(FEATURE_COLS, models["temperature"].feature_importances_)
    ]
    importances.sort(key=lambda item: item["importance"], reverse=True)

    trained_at = datetime.now(IST).isoformat()
    metrics_summary = {
        "location_key": location["location_key"],
        "location_name": location["display_name"],
        "model": "Random Forest Multi-Target Weather Regressor",
        "training_records": int(split_idx),
        "testing_records": int(len(df_feat) - split_idx),
        "total_observations": int(len(df_hist)),
        "mae": target_metrics["temperature"]["mae"],
        "rmse": target_metrics["temperature"]["rmse"],
        "r2": target_metrics["temperature"]["r2"],
        "target_metrics": target_metrics,
        "feature_importances": importances[:10],
        "trained_at": trained_at,
    }

    bundle = {
        "location": location,
        "models": models,
        "metrics": metrics_summary,
        "last_hist_timestamp": df_hist["dt"].iloc[-1].strftime("%Y-%m-%dT%H:%M"),
    }
    with open(_model_path(location["location_key"]), "wb") as fh:
        pickle.dump(bundle, fh)

    return metrics_summary


def load_weather_bundle(location_key: str) -> dict[str, Any] | None:
    path = _model_path(location_key)
    if not os.path.exists(path):
        return None
    with open(path, "rb") as fh:
        return pickle.load(fh)


def _step_feature_vector(dt: datetime, hist_buf: dict[str, list[float]]) -> np.ndarray:
    hour = float(dt.hour)
    doy = float(dt.timetuple().tm_yday)
    temps = hist_buf["temperature"]
    hums = hist_buf["humidity"]
    winds = hist_buf["wind_speed"]
    precs = hist_buf["precipitation"]
    clouds = hist_buf["cloud_cover"]

    vec = np.array(
        [
            math.sin(2 * math.pi * hour / 24.0),
            math.cos(2 * math.pi * hour / 24.0),
            math.sin(2 * math.pi * doy / 365.0),
            math.cos(2 * math.pi * doy / 365.0),
            float(dt.month),
            temps[-1],
            temps[-2],
            temps[-3],
            temps[-24],
            sum(temps[-3:]) / 3.0,
            sum(temps[-24:]) / 24.0,
            hums[-1],
            hums[-2],
            hums[-24],
            sum(hums[-3:]) / 3.0,
            sum(hums[-24:]) / 24.0,
            winds[-1],
            winds[-24],
            sum(winds[-24:]) / 24.0,
            precs[-1],
            precs[-2],
            clouds[-1],
            clouds[-24],
        ],
        dtype=np.float32,
    )
    return vec.reshape(1, -1)


def predict_india_weather(
    location: dict[str, Any],
    hourly_records: list[dict[str, Any]],
    horizon_hours: int = 24,
    target_dt_ist: datetime | None = None,
) -> dict[str, Any]:
    """
    Generate hourly ML weather predictions for an Indian location.
    If target_dt_ist is supplied, ensures predictions reach that date/time (or matches historical observation).
    """
    bundle = load_weather_bundle(location["location_key"])
    if bundle is None:
        train_weather_models(location, hourly_records)
        bundle = load_weather_bundle(location["location_key"])

    models: dict[str, RandomForestRegressor] = bundle["models"]
    now_ist = datetime.now(IST).replace(tzinfo=None, minute=0, second=0, microsecond=0)
    df_all = _build_dataframe(hourly_records)
    df_hist = df_all[df_all["dt"] <= now_ist].reset_index(drop=True)
    if len(df_hist) < 24:
        df_hist = df_all.reset_index(drop=True)

    # Reference Open-Meteo future forecast lookup (if available)
    ref_map: dict[str, dict[str, Any]] = {
        row["timestamp"]: row for row in hourly_records
    }

    last_dt = df_hist["dt"].iloc[-1].to_pydatetime()
    total_steps = max(24, horizon_hours)

    if target_dt_ist is not None:
        target_naive = target_dt_ist.replace(tzinfo=None, minute=0, second=0, microsecond=0)
        delta_h = int((target_naive - last_dt).total_seconds() // 3600)
        if delta_h > total_steps:
            # Cap at 30 days (720h) to keep inference fast & sensible
            total_steps = min(720, delta_h + 12)
    else:
        target_naive = None

    tail = df_hist.tail(24)
    hist_buf: dict[str, list[float]] = {
        t: [float(v) for v in tail[t].tolist()] for t in TARGETS
    }

    predictions: list[dict[str, Any]] = []
    for step in range(1, total_steps + 1):
        dt = last_dt + timedelta(hours=step)
        ts_str = dt.strftime("%Y-%m-%dT%H:%M")
        x_row = _step_feature_vector(dt, hist_buf)

        pred_temp = float(models["temperature"].predict(x_row)[0])
        pred_hum = float(np.clip(models["humidity"].predict(x_row)[0], 5.0, 100.0))
        pred_wind = float(max(0.0, models["wind_speed"].predict(x_row)[0]))
        pred_precip = float(max(0.0, models["precipitation"].predict(x_row)[0]))
        pred_cloud = float(np.clip(models["cloud_cover"].predict(x_row)[0], 0.0, 100.0))

        # Light blend with Open-Meteo reference within 7-day NWP window to anchor synoptic shifts
        ref = ref_map.get(ts_str)
        if ref is not None:
            pred_temp = 0.65 * pred_temp + 0.35 * float(ref["temperature"])
            pred_hum = 0.65 * pred_hum + 0.35 * float(ref["humidity"])
            pred_wind = 0.65 * pred_wind + 0.35 * float(ref["wind_speed"])
            pred_precip = 0.6 * pred_precip + 0.4 * float(ref["precipitation"])
            pred_cloud = 0.65 * pred_cloud + 0.35 * float(ref["cloud_cover"])

        for key, val in (
            ("temperature", pred_temp),
            ("humidity", pred_hum),
            ("wind_speed", pred_wind),
            ("precipitation", pred_precip),
            ("cloud_cover", pred_cloud),
        ):
            hist_buf[key].append(val)

        cond, icon = classify_weather_condition(
            pred_temp, pred_hum, pred_precip, pred_wind, pred_cloud
        )
        rain_prob = int(min(98, max(2, round(pred_precip * 22 + max(0.0, pred_cloud - 55) * 0.45))))

        predictions.append(
            {
                "location_key": location["location_key"],
                "location_name": location["display_name"],
                "timestamp": ts_str,
                "hour": dt.hour,
                "temperature": round(pred_temp, 2),
                "humidity": round(pred_hum, 1),
                "wind_speed": round(pred_wind, 1),
                "precipitation": round(pred_precip, 2),
                "cloud_cover": round(pred_cloud, 0),
                "rain_probability": rain_prob,
                "weather_condition": cond,
                "icon": icon,
                "reference_temperature": round(float(ref["temperature"]), 2) if ref else None,
            }
        )

    target_prediction: dict[str, Any] | None = None
    if target_naive is not None:
        target_ts = target_naive.strftime("%Y-%m-%dT%H:%M")
        # Check if inside future predictions
        match = next((p for p in predictions if p["timestamp"] == target_ts), None)
        if match:
            target_prediction = {**match, "lookup_type": "ml_future_prediction"}
        else:
            # Check historical observation
            obs = ref_map.get(target_ts)
            if obs:
                target_prediction = {
                    "location_key": location["location_key"],
                    "location_name": location["display_name"],
                    "timestamp": target_ts,
                    "hour": target_naive.hour,
                    "temperature": obs["temperature"],
                    "humidity": obs["humidity"],
                    "wind_speed": obs["wind_speed"],
                    "precipitation": obs["precipitation"],
                    "cloud_cover": obs["cloud_cover"],
                    "rain_probability": int(min(98, max(5, obs["precipitation"] * 25 + 10))) if obs["precipitation"] > 0 else 10,
                    "weather_condition": obs["weather_condition"],
                    "icon": obs["icon"],
                    "lookup_type": "historical_observation",
                }
            elif predictions:
                # Fallback to nearest available prediction
                nearest = min(
                    predictions,
                    key=lambda p: abs((datetime.strptime(p["timestamp"], "%Y-%m-%dT%H:%M") - target_naive).total_seconds()),
                )
                target_prediction = {**nearest, "lookup_type": "nearest_ml_prediction"}

    return {
        "metrics": bundle["metrics"],
        "predictions": predictions[:horizon_hours],
        "all_generated_count": len(predictions),
        "target_prediction": target_prediction,
    }
