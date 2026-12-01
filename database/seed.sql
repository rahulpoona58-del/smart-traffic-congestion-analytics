-- Seed data for Smart Traffic Congestion Analytics Platform
-- Aligned with database/schema.sql

-- Insert initial Cameras
INSERT INTO cameras (name, location, zone, stream_url, status, latitude, longitude, ip_address, uptime) VALUES
('MG Road Junction', 'Central Business District', 'Central Zone', 'rtsp://mock-stream.traffic/camera1', 'active', 12.971600, 77.594600, '192.168.10.101', 99.40),
('Silk Board Junction', 'Electronic City Expressway Entrance', 'South Zone', 'rtsp://mock-stream.traffic/camera2', 'active', 12.917600, 77.624400, '192.168.10.102', 98.80),
('Hebbal Outer Ring Road', 'Airport Highway Intersect', 'North Zone', 'rtsp://mock-stream.traffic/camera3', 'active', 13.035800, 77.597800, '192.168.10.103', 99.10),
('Indiranagar 100ft Road', 'Commercial and Shopping District', 'East Zone', 'rtsp://mock-stream.traffic/camera4', 'active', 12.978400, 77.640800, '192.168.10.104', 99.65),
('Koramangala 80ft Road', 'Tech Corridor Link', 'South Zone', 'rtsp://mock-stream.traffic/camera5', 'inactive', 12.935200, 77.624500, '192.168.10.105', 0.00);

-- Seed traffic data for the last 24 hours across active cameras
DO $$
DECLARE
    cam_rec RECORD;
    i INT;
    hr INT;
    t_stamp TIMESTAMP WITH TIME ZONE;
    base_cars INT;
    base_bikes INT;
    base_buses INT;
    base_trucks INT;
    base_rickshaws INT;
    v_total INT;
    d_score DECIMAL(5,2);
    avg_spd DECIMAL(5,2);
    inc_flag BOOLEAN;
BEGIN
    FOR cam_rec IN SELECT id FROM cameras WHERE status = 'active' LOOP
        FOR i IN 0..23 LOOP
            t_stamp := NOW() - (i || ' hours')::INTERVAL;
            hr := EXTRACT(HOUR FROM t_stamp);

            -- Rush hours (8-10 AM, 5-8 PM) vs normal hours vs night hours
            IF hr IN (8, 9, 10, 17, 18, 19, 20) THEN
                base_cars := 20 + (random() * 15)::INT;
                base_bikes := 30 + (random() * 25)::INT;
                base_buses := 4 + (random() * 4)::INT;
                base_trucks := 1 + (random() * 2)::INT;
                base_rickshaws := 15 + (random() * 10)::INT;
            ELSIF hr IN (0, 1, 2, 3, 4, 5) THEN
                base_cars := 2 + (random() * 5)::INT;
                base_bikes := 5 + (random() * 8)::INT;
                base_buses := 0;
                base_trucks := 5 + (random() * 8)::INT;
                base_rickshaws := 1 + (random() * 4)::INT;
            ELSE
                base_cars := 10 + (random() * 10)::INT;
                base_bikes := 15 + (random() * 15)::INT;
                base_buses := 2 + (random() * 2)::INT;
                base_trucks := 1 + (random() * 2)::INT;
                base_rickshaws := 8 + (random() * 6)::INT;
            END IF;

            v_total := base_cars + base_bikes + base_buses + base_trucks + base_rickshaws;

            -- Weighted PCU congestion score (Car=1.0, Bike=0.5, Rickshaw=1.0, Bus=3.0, Truck=3.0)
            d_score := LEAST(
                99.50,
                ROUND(((base_cars * 1.0 + base_bikes * 0.5 + base_buses * 3.0 + base_trucks * 3.0 + base_rickshaws * 1.0) / 45.0 * 100)::NUMERIC, 2)
            );

            IF d_score > 80.0 THEN
                avg_spd := ROUND((8.0 + random() * 8.0)::NUMERIC, 2);
            ELSIF d_score > 60.0 THEN
                avg_spd := ROUND((18.0 + random() * 12.0)::NUMERIC, 2);
            ELSIF d_score > 30.0 THEN
                avg_spd := ROUND((32.0 + random() * 14.0)::NUMERIC, 2);
            ELSE
                avg_spd := ROUND((50.0 + random() * 15.0)::NUMERIC, 2);
            END IF;

            inc_flag := (d_score > 85.0 AND random() < 0.2);

            INSERT INTO traffic_data (
                camera_id, timestamp, vehicle_count,
                car_count, bike_count, bus_count, truck_count, auto_rickshaw_count,
                congestion_score, average_speed, incident_flag
            ) VALUES (
                cam_rec.id, t_stamp, v_total,
                base_cars, base_bikes, base_buses, base_trucks, base_rickshaws,
                d_score, avg_spd, inc_flag
            );
        END LOOP;
    END LOOP;
END $$;

-- Seed Alerts (Incidents)
INSERT INTO alerts (camera_id, type, description, severity, status, timestamp)
SELECT id, 'stopped_vehicle', 'SUV stopped in the middle lane causing tailbacks', 'high', 'active', NOW() - INTERVAL '12 minutes'
FROM cameras WHERE name = 'MG Road Junction'
UNION ALL
SELECT id, 'wrong_side', 'Two-wheeler detected riding in reverse direction against traffic', 'critical', 'active', NOW() - INTERVAL '5 minutes'
FROM cameras WHERE name = 'Silk Board Junction'
UNION ALL
SELECT id, 'sudden_congestion', 'Sudden traffic speed drop of 40% detected within 3 minutes', 'medium', 'resolved', NOW() - INTERVAL '2 hours'
FROM cameras WHERE name = 'Hebbal Outer Ring Road'
UNION ALL
SELECT id, 'stopped_vehicle', 'Delivery truck stopped near bus stand obstructing transit lane', 'medium', 'active', NOW() - INTERVAL '45 minutes'
FROM cameras WHERE name = 'Indiranagar 100ft Road';

-- Seed Predictions (Forecasts for 15, 30, and 60 minutes)
INSERT INTO predictions (camera_id, time_horizon, predicted_density, predicted_congestion_level, timestamp)
SELECT id, 15, 68.50, 'high', NOW() + INTERVAL '15 minutes' FROM cameras WHERE name = 'MG Road Junction'
UNION ALL
SELECT id, 30, 74.20, 'high', NOW() + INTERVAL '30 minutes' FROM cameras WHERE name = 'MG Road Junction'
UNION ALL
SELECT id, 60, 52.80, 'medium', NOW() + INTERVAL '60 minutes' FROM cameras WHERE name = 'MG Road Junction'
UNION ALL
SELECT id, 15, 82.10, 'critical', NOW() + INTERVAL '15 minutes' FROM cameras WHERE name = 'Silk Board Junction'
UNION ALL
SELECT id, 30, 88.40, 'critical', NOW() + INTERVAL '30 minutes' FROM cameras WHERE name = 'Silk Board Junction'
UNION ALL
SELECT id, 60, 91.00, 'critical', NOW() + INTERVAL '60 minutes' FROM cameras WHERE name = 'Silk Board Junction';
