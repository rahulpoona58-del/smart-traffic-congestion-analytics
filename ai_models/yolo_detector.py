import importlib.util
import logging
import os
import random
import time
import numpy as np

logger = logging.getLogger("traffic.ai.yolo")

try:
    import cv2
except ImportError:
    cv2 = None

HAS_YOLO = importlib.util.find_spec("ultralytics") is not None


def _get_default_yolo_settings():
    try:
        from app.config import Config
        return (
            Config.YOLO_MODEL_PATH,
            Config.YOLO_CONFIDENCE,
            Config.YOLO_DEVICE,
            Config.SIMULATION_MODE,
        )
    except Exception:
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return (
            os.environ.get("YOLO_MODEL_PATH", os.path.join(repo_root, "ai_models", "weights", "yolov8n.pt")),
            float(os.environ.get("YOLO_CONFIDENCE", 0.25)),
            os.environ.get("YOLO_DEVICE", "auto"),
            os.environ.get("SIMULATION_MODE", "True").lower() in ("true", "1", "yes"),
        )


class YOLODetector:
    """
    Vehicle detector using Ultralytics YOLOv8 with lazy weight loading
    and a clearly separated diurnal Simulation Mode fallback.
    """

    COCO_VEHICLE_CLASSES = {
        2: "car",
        3: "bike",     # COCO class 3 = motorcycle; mapped to 'bike' for schema/UI consistency
        5: "bus",
        7: "truck",
    }

    def __init__(self, model_path=None, confidence=None, device=None, force_simulation=None):
        def_path, def_conf, def_device, def_sim = _get_default_yolo_settings()

        self.model_path = model_path or def_path
        self.confidence = float(confidence if confidence is not None else def_conf)
        self.device = device or def_device
        self.force_simulation = def_sim if force_simulation is None else bool(force_simulation)

        self.model = None
        self._load_attempted = False
        self.classes_map = dict(self.COCO_VEHICLE_CLASSES)

        if self.force_simulation or not HAS_YOLO:
            logger.info(
                "YOLODetector initialized in Simulation Mode (force_simulation=%s, has_ultralytics=%s).",
                self.force_simulation,
                HAS_YOLO,
            )
        else:
            logger.info(
                "YOLODetector configured for lazy YOLOv8 loading (weights=%s, conf=%.2f, device=%s).",
                self.model_path,
                self.confidence,
                self.device,
            )

    def _resolve_device(self):
        if self.device and self.device != "auto":
            return self.device
        try:
            import torch
            return "cuda" if torch.cuda.is_available() else "cpu"
        except Exception:
            return "cpu"

    def _load_model(self):
        """Lazily loads YOLOv8 weights on first real inference call."""
        if self.model is not None or self._load_attempted or self.force_simulation or not HAS_YOLO:
            return self.model is not None

        self._load_attempted = True
        try:
            from ultralytics import YOLO

            weights_dir = os.path.dirname(self.model_path)
            if weights_dir:
                os.makedirs(weights_dir, exist_ok=True)

            self.model = YOLO(self.model_path)
            resolved_device = self._resolve_device()
            self.device = resolved_device
            logger.info("Lazily loaded YOLOv8 model '%s' on device '%s'.", self.model_path, resolved_device)
            return True
        except Exception as e:
            logger.warning("Failed to load YOLOv8 weights (%s); using Simulation Mode fallback.", e)
            self.model = None
            return False

    @property
    def is_simulated(self):
        return self.force_simulation or not HAS_YOLO or (self._load_attempted and self.model is None)

    def detect(self, frame_or_path, camera_id=1, use_tracker=True):
        """
        Processes an image/frame and returns:
        1. processed_frame: numpy array with bounding boxes drawn
        2. vehicle_counts: dict with counts of car, bike, bus, truck, rickshaw
        3. detections: list of dicts with track_id, class, confidence, box [x1, y1, x2, y2]
        """
        if self.force_simulation or cv2 is None or not HAS_YOLO:
            return self._simulate_detection(frame_or_path, camera_id)

        if frame_or_path is None:
            return self._simulate_detection(None, camera_id)

        if not self._load_model():
            return self._simulate_detection(frame_or_path, camera_id)

        if isinstance(frame_or_path, str):
            frame = cv2.imread(frame_or_path)
            if frame is None:
                raise ValueError(f"Could not read image from path: {frame_or_path}")
        else:
            frame = frame_or_path.copy()

        try:
            results = None
            if use_tracker:
                try:
                    results = self.model.track(
                        frame,
                        persist=True,
                        conf=self.confidence,
                        device=self._resolve_device(),
                        verbose=False,
                    )[0]
                except Exception as track_err:
                    logger.debug("YOLO tracker unavailable (%s); falling back to single-frame predict.", track_err)

            if results is None:
                results = self.model.predict(
                    frame,
                    conf=self.confidence,
                    device=self._resolve_device(),
                    verbose=False,
                )[0]

            detections = []
            counts = {"car": 0, "bike": 0, "bus": 0, "truck": 0, "rickshaw": 0}

            boxes = getattr(results, "boxes", None) or []
            for idx, r in enumerate(boxes):
                cls_id = int(r.cls[0].item())
                conf = float(r.conf[0].item())

                if cls_id in self.classes_map:
                    cls_name = self.classes_map[cls_id]
                    box = r.xyxy[0].cpu().numpy().astype(int)
                    track_id = int(r.id[0].item()) if getattr(r, "id", None) is not None else idx + 1

                    counts[cls_name] += 1
                    detections.append({
                        "track_id": track_id,
                        "class": cls_name,
                        "confidence": round(conf, 3),
                        "box": [int(box[0]), int(box[1]), int(box[2]), int(box[3])],
                    })
                    self._draw_box(frame, box, cls_name, conf)

            return frame, counts, detections
        except Exception as e:
            logger.warning("YOLO inference failed (%s); falling back to Simulation Mode.", e)
            return self._simulate_detection(frame_or_path, camera_id)

    def detect_video(self, video_path, camera_id=1, max_frames=30, sample_stride=5):
        """Processes frames from a video/RTSP stream and aggregates detections."""
        if cv2 is None:
            raise RuntimeError("OpenCV is required to process video inputs.")

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"Could not open video source: {video_path}")

        frame_idx = 0
        processed = 0
        last_result = None
        unique_tracks = {}
        try:
            while processed < max_frames:
                ret, frame = cap.read()
                if not ret:
                    break
                if frame_idx % sample_stride == 0:
                    proc_frame, counts, detections = self.detect(frame, camera_id=camera_id, use_tracker=True)
                    for det in detections:
                        unique_tracks[det["track_id"]] = det["class"]
                    last_result = (proc_frame, counts, detections)
                    processed += 1
                frame_idx += 1
        finally:
            cap.release()

        if last_result is None:
            raise ValueError("Video stream contained zero readable frames.")

        return {
            "frames_processed": processed,
            "last_frame": last_result[0],
            "last_counts": last_result[1],
            "last_detections": last_result[2],
            "unique_tracked_vehicles": len(unique_tracks),
            "is_simulated": self.is_simulated,
        }

    def _draw_box(self, frame, box, cls_name, conf):
        colors = {
            "car": (255, 140, 0),
            "bike": (50, 205, 50),
            "bus": (220, 20, 60),
            "truck": (138, 43, 226),
            "rickshaw": (255, 215, 0),
        }
        color = colors.get(cls_name, (0, 255, 255))

        cv2.rectangle(frame, (box[0], box[1]), (box[2], box[3]), color, 2)
        label = f"{cls_name} {conf:.2f}"
        (w, _), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.rectangle(frame, (box[0], max(0, box[1] - 20)), (box[0] + w, box[1]), color, -1)
        cv2.putText(frame, label, (box[0], max(12, box[1] - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)

    def _simulate_detection(self, frame_or_path, camera_id=1):
        """
        Generates simulated bounding boxes and diurnal counts when YOLOv8 weights or OpenCV
        are unavailable, or when SIMULATION_MODE=True.
        """
        if cv2 is not None and isinstance(frame_or_path, str):
            frame = cv2.imread(frame_or_path)
            if frame is None:
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
        elif cv2 is not None and frame_or_path is not None:
            frame = frame_or_path.copy()
        else:
            frame = np.zeros((480, 640, 3), dtype=np.uint8)

        height, width = frame.shape[:2] if frame is not None else (480, 640)
        current_hour = time.localtime().tm_hour

        if camera_id == 1:
            multiplier = 1.2
        elif camera_id == 2:
            multiplier = 1.6
        elif camera_id == 3:
            multiplier = 1.0
        else:
            multiplier = 0.8

        if current_hour in (8, 9, 10, 17, 18, 19, 20):
            base_cnt = int(25 * multiplier)
        elif current_hour in (0, 1, 2, 3, 4, 5):
            base_cnt = int(6 * multiplier)
        else:
            base_cnt = int(14 * multiplier)

        rng = random.Random(int(time.time()) + camera_id)
        base_cnt = max(3, base_cnt + rng.randint(-4, 4))

        car_cnt = int(base_cnt * 0.45)
        bike_cnt = int(base_cnt * 0.35)
        bus_cnt = int(base_cnt * 0.05)
        truck_cnt = int(base_cnt * 0.03)
        rickshaw_cnt = max(0, base_cnt - (car_cnt + bike_cnt + bus_cnt + truck_cnt))

        counts = {
            "car": car_cnt,
            "bike": bike_cnt,
            "bus": bus_cnt,
            "truck": truck_cnt,
            "rickshaw": rickshaw_cnt,
        }

        detections = []
        track_seq = 1
        for vehicle_type, count in counts.items():
            sim_boxes = self._generate_simulated_boxes(width, height, count, camera_id, vehicle_type, track_seq)
            track_seq += count
            for box_info in sim_boxes:
                detections.append(box_info)
                if cv2 is not None:
                    self._draw_box(frame, box_info["box"], vehicle_type, box_info["confidence"])

        return frame, counts, detections

    def _generate_simulated_boxes(self, width, height, count, seed_id, vehicle_type, start_track_id=1):
        boxes = []
        rng = random.Random(int(time.time() * 1000) % 100000 + seed_id + hash(vehicle_type) % 997)

        sizes = {
            "car": (int(width * 0.12), int(height * 0.12)),
            "bike": (int(width * 0.06), int(height * 0.08)),
            "bus": (int(width * 0.22), int(height * 0.25)),
            "truck": (int(width * 0.20), int(height * 0.28)),
            "rickshaw": (int(width * 0.09), int(height * 0.10)),
        }
        w_size, h_size = sizes[vehicle_type]

        for idx in range(count):
            lane = rng.choice([0.2, 0.4, 0.6, 0.8])
            y1 = int(height * (0.3 + rng.random() * 0.5))
            scale = y1 / height

            w_scaled = int(w_size * (0.5 + scale * 0.8))
            h_scaled = int(h_size * (0.5 + scale * 0.8))

            center_x = int(width * lane + (rng.random() - 0.5) * 100 * scale)
            x1 = max(0, center_x - w_scaled // 2)
            y1 = max(0, y1 - h_scaled // 2)
            x2 = min(width, x1 + w_scaled)
            y2 = min(height, y1 + h_scaled)

            boxes.append({
                "track_id": start_track_id + idx,
                "class": vehicle_type,
                "confidence": round(0.75 + rng.random() * 0.22, 2),
                "box": [x1, y1, x2, y2],
            })

        return boxes
