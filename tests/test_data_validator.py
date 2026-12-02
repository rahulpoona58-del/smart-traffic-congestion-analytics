import os
import sys
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from ai_models.data_validator import validate_and_clean_traffic_df


def test_data_validator_cleans_duplicates_invalid_rows_and_computes_pcu():
    raw_df = pd.DataFrame([
        # Valid row
        {"camera_id": 1, "timestamp": "2026-12-01T10:00:00Z", "car_count": 6, "bike_count": 4, "bus_count": 1, "truck_count": 0, "auto_rickshaw_count": 2},
        # Duplicate (camera_id=1, timestamp=10:00) -> should keep last
        {"camera_id": 1, "timestamp": "2026-12-01T10:00:00Z", "car_count": 9, "bike_count": 2, "bus_count": 1, "truck_count": 0, "auto_rickshaw_count": 1},
        # Negative count -> should reject
        {"camera_id": 1, "timestamp": "2026-12-01T10:05:00Z", "car_count": -3, "bike_count": 2, "bus_count": 0, "truck_count": 0, "auto_rickshaw_count": 0},
        # Invalid timestamp -> should reject
        {"camera_id": 1, "timestamp": "not-a-timestamp", "car_count": 5, "bike_count": 2, "bus_count": 0, "truck_count": 0, "auto_rickshaw_count": 0},
        # Unknown camera_id -> should reject
        {"camera_id": 999, "timestamp": "2026-12-01T10:10:00Z", "car_count": 5, "bike_count": 2, "bus_count": 0, "truck_count": 0, "auto_rickshaw_count": 0},
    ])

    cleaned, report = validate_and_clean_traffic_df(raw_df, valid_camera_ids={1, 2})
    assert report["total_rows"] == 5
    assert report["accepted_rows"] == 1
    assert report["duplicates_removed"] == 1
    assert report["rejected_rows"] == 3
    assert cleaned.iloc[0]["car_count"] == 9
    assert cleaned.iloc[0]["vehicle_count"] == 13
    assert cleaned.iloc[0]["congestion_score"] > 0.0
