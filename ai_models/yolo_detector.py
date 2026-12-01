import logging
import random
import time
import numpy as np

logger = logging.getLogger("traffic.ai.yolo")

try:
    import cv2
except ImportError:
    cv2 = None

try:
    from ultralytics import YOLO
    HAS_YOLO = True
except ImportError:
    YOLO = None
    HAS_YOLO = False


class YOLODetector:
    def __init__(self, model_path="yolov8n.pt", force_simulation=False):
        self.force_simulation = force_simulation
        self.model = None
        self.classes_map = {
            2: "car",
            3: "bike",
            5: "bus",
            7: "truck",
        }

        if HAS_YOLO and not force_simulation:
            try:
                self.model = YOLO(model_path)
                logger.info("Loaded YOLOv8 model from %s successfully.", model_path)
            except Exception as e:
                logger.warning("Error loading YOLO model: %s. Falling back to Simulation Mode.", e)
                self.model = None
        else:
            logger.info("YOLODetector running in Simulation Mode.")

    def detect(self, frame_or_path, camera_id=1):
        """
        Processes an image/frame and returns:
        1. processed_frame: image with bounding boxes drawn
        2. vehicle_counts: dict with counts of car, bike, bus, truck, rickshaw
        3. detections: list of dicts with track_id, class, confidence, and box [x1, y1, x2, y2]
        """
        if cv2 is None or self.model is None:
            return self._simulate_detection(frame_or_path, camera_id)

        if isinstance(frame_or_path, str):
            frame = cv2.imread(frame_or_path)
            if frame is None:
                raise ValueError(f"Could not read image from path: {frame_or_path}")
        elif frame_or_path is not None:
            frame = frame_or_path.copy()
        else:
            return self._simulate_detection(None, camera_id)

        try:
            # Use model.track when supported so vehicles carry persistent track_ids
            results = self.model.track(frame, persist=True, verbose=False)[0]
            detections = []
            counts = {"car": 0, "bike": 0, "bus": 0, "truck": 0, "rickshaw": 0}

            for idx, r in enumerate(results.boxes):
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
            logger.warning("YOLO inference failed: %s. Falling back to Simulation Mode.", e)
            return self._simulate_detection(frame_or_path, camera_id)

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
