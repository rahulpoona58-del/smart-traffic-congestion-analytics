import math
import time


class IncidentDetector:
    """
    Detects traffic incidents from frame detections and density time series:
    1. Stopped vehicle detection via per-camera tracked centroid displacement.
    2. Wrong-side driving detection via directional trajectory vector reversal.
    3. Sudden congestion detection via rapid density rate-of-change (>= +25%).
    """

    def __init__(self, stopped_threshold_px=3.0, stopped_min_frames=3, wrong_side_dy_threshold=-15.0):
        # schema: { (camera_id, track_id): [ (timestamp, centroid_x, centroid_y, v_type), ... ] }
        self.vehicle_trajectories = {}
        # schema: { camera_id: (timestamp, density_score) }
        self.last_density_check = {}
        self.stopped_threshold_px = stopped_threshold_px
        self.stopped_min_frames = stopped_min_frames
        self.wrong_side_dy_threshold = wrong_side_dy_threshold

    def process_frame_data(self, camera_id, current_density, detections):
        """
        Processes frame detections and density metrics and returns detected incident alerts.
        detections: list of dicts with 'class', 'confidence', 'box' [x1, y1, x2, y2], optional 'track_id'
        """
        alerts = []
        now = time.time()
        reported_types = set()

        # 1. Trajectory tracking for stopped vehicles & wrong-side motion
        for idx, d in enumerate(detections or []):
            box = d.get("box", [])
            if len(box) != 4:
                continue

            v_type = d.get("class", "car")
            track_id = d.get("track_id")
            if track_id is None:
                continue

            cx = (box[0] + box[2]) / 2.0
            cy = (box[1] + box[3]) / 2.0
            key = (camera_id, track_id)

            history = self.vehicle_trajectories.setdefault(key, [])
            history.append((now, cx, cy, v_type))
            # Retain recent trajectory window (last 10 observations)
            if len(history) > 10:
                history.pop(0)

            # Prune stale history older than 120s
            while history and (now - history[0][0]) > 120.0:
                history.pop(0)

            if len(history) >= self.stopped_min_frames and "stopped_vehicle" not in reported_types:
                recent = history[-self.stopped_min_frames:]
                max_disp = max(
                    math.hypot(recent[i][1] - recent[0][1], recent[i][2] - recent[0][2])
                    for i in range(1, len(recent))
                )
                if max_disp <= self.stopped_threshold_px and recent[-1][0] > recent[0][0]:
                    reported_types.add("stopped_vehicle")
                    alerts.append({
                        "camera_id": camera_id,
                        "type": "stopped_vehicle",
                        "description": f"Warning: Stationary {v_type} (Track #{track_id}) detected across consecutive frames.",
                        "severity": "high",
                    })

            # Wrong-side movement: moving upward (negative dy) beyond threshold against expected downward flow
            if len(history) >= 2 and "wrong_side" not in reported_types:
                dy = history[-1][2] - history[-2][2]
                if dy <= self.wrong_side_dy_threshold:
                    reported_types.add("wrong_side")
                    alerts.append({
                        "camera_id": camera_id,
                        "type": "wrong_side",
                        "description": f"Critical: Counter-flow {v_type} (Track #{track_id}) detected moving opposite lane direction.",
                        "severity": "critical",
                    })

        # 2. Sudden Congestion Alerts (Rate of change check)
        if camera_id in self.last_density_check:
            last_time, last_density = self.last_density_check[camera_id]
            time_delta = now - last_time

            if 0 < time_delta < 300:
                density_delta = float(current_density) - float(last_density)
                if density_delta >= 25.0:
                    alerts.append({
                        "camera_id": camera_id,
                        "type": "sudden_congestion",
                        "description": f"Alert: Rapid density spike (+{round(density_delta, 1)}%) detected in under {max(1, int(time_delta))} seconds.",
                        "severity": "medium",
                    })

        self.last_density_check[camera_id] = (now, float(current_density))
        return alerts
