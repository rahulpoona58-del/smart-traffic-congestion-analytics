import pandas as pd
from ai_models.density_engine import TrafficDensityEngine


def validate_and_clean_traffic_df(df, valid_camera_ids=None, density_engine=None):
    """
    Validates and preprocesses an external traffic DataFrame:
    - Verifies required columns (`camera_id`, `timestamp`)
    - Coerces numeric counts and drops rows with invalid camera IDs or invalid timestamps
    - Rejects negative counts/speeds and clamps/computes congestion_score via PCU engine
    - Removes duplicate `(camera_id, timestamp)` records and sorts chronologically

    Returns `(cleaned_df, validation_report)`.
    """
    if df is None or df.empty:
        return pd.DataFrame(), {
            "total_rows": 0,
            "accepted_rows": 0,
            "duplicates_removed": 0,
            "rejected_rows": 0,
            "errors": ["Input CSV is empty."],
        }

    required = {"camera_id", "timestamp"}
    missing_cols = required - set(df.columns)
    if missing_cols:
        return pd.DataFrame(), {
            "total_rows": len(df),
            "accepted_rows": 0,
            "duplicates_removed": 0,
            "rejected_rows": len(df),
            "errors": [f"Missing required columns: {sorted(missing_cols)}"],
        }

    work = df.copy()
    total_rows = len(work)
    errors = []

    work["timestamp"] = pd.to_datetime(work["timestamp"], errors="coerce", utc=True)
    invalid_ts = work["timestamp"].isna()
    if invalid_ts.any():
        errors.append(f"Dropped {int(invalid_ts.sum())} row(s) with unparseable timestamps.")
    work = work[~invalid_ts]

    work["camera_id"] = pd.to_numeric(work["camera_id"], errors="coerce")
    invalid_cam = work["camera_id"].isna()
    if invalid_cam.any():
        errors.append(f"Dropped {int(invalid_cam.sum())} row(s) with non-numeric camera_id.")
    work = work[~invalid_cam]
    work["camera_id"] = work["camera_id"].astype(int)

    if valid_camera_ids is not None:
        valid_set = set(valid_camera_ids)
        unknown_cam = ~work["camera_id"].isin(valid_set)
        if unknown_cam.any():
            errors.append(f"Dropped {int(unknown_cam.sum())} row(s) referencing unknown camera_id.")
        work = work[~unknown_cam]

    count_cols = ["car_count", "bike_count", "bus_count", "truck_count", "auto_rickshaw_count"]
    for col in count_cols:
        if col not in work.columns:
            work[col] = 0
        work[col] = pd.to_numeric(work[col], errors="coerce").fillna(0)

    neg_mask = (work[count_cols] < 0).any(axis=1)
    if neg_mask.any():
        errors.append(f"Dropped {int(neg_mask.sum())} row(s) with negative vehicle counts.")
    work = work[~neg_mask]

    for col in count_cols:
        work[col] = work[col].astype(int)

    before_dedup = len(work)
    work = work.drop_duplicates(subset=["camera_id", "timestamp"], keep="last")
    duplicates_removed = before_dedup - len(work)

    work = work.sort_values(by=["camera_id", "timestamp"]).reset_index(drop=True)

    engine = density_engine or TrafficDensityEngine()
    work["vehicle_count"] = work[count_cols].sum(axis=1).astype(int)

    if "congestion_score" in work.columns:
        work["congestion_score"] = pd.to_numeric(work["congestion_score"], errors="coerce")
    else:
        work["congestion_score"] = pd.NA

    computed_scores = []
    for _, row in work.iterrows():
        raw_score = row["congestion_score"]
        if pd.isna(raw_score) or raw_score < 0 or raw_score > 100:
            res = engine.calculate_density({
                "car": int(row["car_count"]),
                "bike": int(row["bike_count"]),
                "bus": int(row["bus_count"]),
                "truck": int(row["truck_count"]),
                "rickshaw": int(row["auto_rickshaw_count"]),
            })
            computed_scores.append(float(res["density_score"]))
        else:
            computed_scores.append(round(float(raw_score), 2))
    work["congestion_score"] = computed_scores

    if "average_speed" in work.columns:
        work["average_speed"] = pd.to_numeric(work["average_speed"], errors="coerce")
    else:
        work["average_speed"] = pd.NA

    work["average_speed"] = work.apply(
        lambda r: round(max(3.0, 65.0 - float(r["congestion_score"]) * 0.5), 2)
        if (pd.isna(r["average_speed"]) or r["average_speed"] < 0 or r["average_speed"] > 150)
        else round(float(r["average_speed"]), 2),
        axis=1,
    )

    if "incident_flag" not in work.columns:
        work["incident_flag"] = False
    work["incident_flag"] = work["incident_flag"].fillna(False).astype(bool)

    return work, {
        "total_rows": total_rows,
        "accepted_rows": len(work),
        "duplicates_removed": duplicates_removed,
        "rejected_rows": total_rows - len(work) - duplicates_removed,
        "errors": errors,
    }
