class SmartSignalOptimizer:
    def __init__(self, min_green=15, max_green=95, base_cycle=60):
        self.min_green = min_green
        self.max_green = max_green
        self.base_cycle = base_cycle

    def optimize_signal(self, current_density, vehicle_counts, camera_id=1):
        """
        Recommends signal timing based on real-time traffic demand.
        current_density: float between 0.0 and 100.0
        vehicle_counts: dict with counts of 'car', 'bike', 'bus', 'truck', 'rickshaw'
        """
        # Calculate standard queuing units (using PCUs)
        pcu_weights = {
            "car": 1.0,
            "bike": 0.4,
            "rickshaw": 0.8,
            "bus": 2.2,
            "truck": 2.8
        }
        
        active_pcu = sum(vehicle_counts.get(v_type, 0) * weight for v_type, weight in pcu_weights.items())
        
        # 1. Calculate optimal green light duration
        # Simple Webster adaptation: Green = MinGreen + (Density / 100) * (MaxGreen - MinGreen)
        # Heavy vehicle (bus/truck) count increases green timing priority
        heavy_vehicles = vehicle_counts.get("bus", 0) + vehicle_counts.get("truck", 0)
        priority_boost = min(15, heavy_vehicles * 4.0)
        
        raw_green = self.min_green + (current_density / 100.0) * (self.max_green - self.min_green) + priority_boost
        recommended_green = int(min(self.max_green, max(self.min_green, raw_green)))

        # 2. Cycle Split
        # Allocate cycle percentages. Imagine 4 standard phases: North-South, East-West, Left-Turns, and Pedestrian.
        # This camera represents Phase 1.
        other_phases_density = 45.0  # Assumed average other lanes
        total_intersection_demand = current_density + other_phases_density
        
        if total_intersection_demand <= 0:
            phase_split = 25.0
        else:
            phase_split = round((current_density / total_intersection_demand) * 100, 1)
            # Ensure it fits within safe margins
            phase_split = max(15.0, min(65.0, phase_split))

        # 3. Calculate Delay Reduction
        # Prefix standard timings are usually 35 seconds.
        # Saving represents idle-time reduction. High density signal extension reduces overall queue clearing delay.
        if current_density > 75.0:
            # Extending green saves clearing delays
            delay_saved_pct = round(15.0 + (current_density - 75.0) * 0.45, 1)
        elif current_density < 25.0:
            # Cutting green short saves idle delays on other lanes
            delay_saved_pct = round(20.0 + (25.0 - current_density) * 0.6, 1)
        else:
            delay_saved_pct = round(8.0 + (current_density / 10.0), 1)

        # Ensure delay savings are positive and capped
        delay_saved_pct = max(5.0, min(38.0, delay_saved_pct))

        # 4. Phase recommendation
        if current_density < 30.0:
            action = "SKIP_EARLY" # Can terminate green early
            signal_state = "GREEN_REDUCING"
        elif current_density > 80.0:
            action = "EXTEND_MAX" # Keep green open as long as possible
            signal_state = "GREEN_EXTENDING"
        else:
            action = "STANDARD_CYCLE"
            signal_state = "STABLE"

        return {
            "camera_id": camera_id,
            "recommended_green_seconds": recommended_green,
            "current_cycle_seconds": int(self.base_cycle + (recommended_green - 30)),
            "phase_split_percentage": phase_split,
            "delay_saved_percentage": delay_saved_pct,
            "optimizer_state": signal_state,
            "recommended_action": action,
            "active_pcu_units": round(active_pcu, 2)
        }
