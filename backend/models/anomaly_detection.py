"""
anomaly_detection.py - Isolation Forest anomaly detector.
Uses actual MongoDB data. No hardcoded thresholds.
"""

import logging
from datetime import datetime, timezone
from pathlib import Path
import pickle

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

logger = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).parent.parent / "ml_models"
MODEL_DIR.mkdir(exist_ok=True)
ANOMALY_MODEL_PATH = MODEL_DIR / "anomaly_model.pkl"


def _build_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["hour"] = df["timestamp"].dt.hour
    df["day_of_week"] = df["timestamp"].dt.dayofweek
    df["building_enc"] = df["building_id"].astype("category").cat.codes

    # Rolling mean per building (for deviation feature)
    df = df.sort_values(["building_id", "timestamp"])
    df["rolling_mean_24"] = (
        df.groupby("building_id")["energy_consumption"]
        .transform(lambda x: x.rolling(24, min_periods=1).mean())
    )
    df["deviation"] = df["energy_consumption"] - df["rolling_mean_24"]
    return df


def _feature_columns(df: pd.DataFrame) -> list[str]:
    candidates = [
        "energy_consumption", "temperature", "humidity", "occupancy",
        "hour", "day_of_week", "building_enc", "deviation",
    ]
    return [c for c in candidates if c in df.columns]


def detect(records: list[dict], contamination: float = 0.05) -> list[dict]:
    """
    Run Isolation Forest on records. Returns anomaly result dicts.
    contamination: expected proportion of anomalies (default 5%).
    """
    if not records:
        raise ValueError("No records to detect anomalies on.")

    df = pd.DataFrame(records)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp", "energy_consumption"])
    df = df.sort_values("timestamp").reset_index(drop=True)

    df = _build_features(df)
    feature_cols = _feature_columns(df)
    df_feat = df[feature_cols].fillna(0)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(df_feat)

    clf = IsolationForest(
        n_estimators=200,
        contamination=contamination,
        random_state=42,
        n_jobs=-1,
    )
    clf.fit(X_scaled)
    predictions = clf.predict(X_scaled)   # 1 = normal, -1 = anomaly
    scores = clf.decision_function(X_scaled)   # higher = more normal

    # Save model
    with open(ANOMALY_MODEL_PATH, "wb") as f:
        pickle.dump({"model": clf, "scaler": scaler, "feature_cols": feature_cols}, f)

    # Compute per-building rolling mean for "expected" energy
    df["expected_energy"] = df["rolling_mean_24"]

    # Severity mapping based on anomaly score percentiles
    anomaly_mask = predictions == -1
    anomaly_scores = scores[anomaly_mask]

    results = []
    for idx in df[anomaly_mask].index:
        row = df.loc[idx]
        score = float(scores[idx])
        # Normalize severity: the more negative the score, the higher the severity
        # Use percentile among anomalies
        if len(anomaly_scores) > 0:
            pct = np.percentile(anomaly_scores, [33, 66])
            if score <= pct[0]:
                severity = "High"
            elif score <= pct[1]:
                severity = "Medium"
            else:
                severity = "Low"
        else:
            severity = "Low"

        results.append({
            "building_id": str(row["building_id"]),
            "timestamp": row["timestamp"].isoformat(),
            "actual_energy": round(float(row["energy_consumption"]), 4),
            "expected_energy": round(float(row["expected_energy"]), 4) if not pd.isna(row["expected_energy"]) else None,
            "anomaly_score": round(score, 6),
            "severity": severity,
            "status": "Possible abnormal energy usage detected.",
            "detected_at": datetime.now(timezone.utc).isoformat(),
        })

    logger.info(
        "Anomaly detection complete — %d anomalies out of %d records (contamination=%.2f).",
        len(results), len(df), contamination,
    )
    return results
