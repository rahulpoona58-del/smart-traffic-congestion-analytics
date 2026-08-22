class TrafficDensityEngine:
    def __init__(self, pcu_weights=None, default_capacity=30.0):
        """
        pcu_weights: Passenger Car Unit weights for standard vehicle types.
        Allows large vehicles (buses/trucks) to weigh heavier on traffic metrics.
        """
        if pcu_weights is None:
            try:
                from app.config import Config
                self.pcu_weights = Config.PCU_WEIGHTS
            except Exception:
                self.pcu_weights = {
                    "car": 1.0,
                    "bike": 0.5,
                    "motorcycle": 0.5,
                    "rickshaw": 1.0,
                    "auto_rickshaw": 1.0,
                    "bus": 3.0,
                    "truck": 3.0
                }
        else:
            self.pcu_weights = pcu_weights
        self.default_capacity = default_capacity

    def calculate_density(self, vehicle_counts, camera_capacity=None):
        """
        Calculates density score and congestion levels.
        vehicle_counts: dict containing counts of 'car', 'bike', 'bus', 'truck', 'rickshaw'
        camera_capacity: maximum capacity (PCU) for the camera view field
        """
        capacity = camera_capacity if camera_capacity is not None else self.default_capacity
        
        # Calculate total Passenger Car Units (PCU) currently active
        pcu_sum = 0.0
        total_vehicles = 0
        
        for vehicle_type, count in vehicle_counts.items():
            weight = self.pcu_weights.get(vehicle_type, 1.0)
            pcu_sum += count * weight
            total_vehicles += count

        # Density score capped at 100.0%
        if capacity <= 0:
            density_score = 0.0
        else:
            density_score = round(min(100.0, (pcu_sum / capacity) * 100.0), 2)

        # Classify congestion levels based on calculated density
        if density_score < 30.0:
            congestion_level = "low"
        elif density_score < 60.0:
            congestion_level = "medium"
        elif density_score < 80.0:
            congestion_level = "high"
        else:
            congestion_level = "critical"

        return {
            "density_score": density_score,
            "congestion_level": congestion_level,
            "pcu_total": round(pcu_sum, 2),
            "total_vehicles": total_vehicles
        }
