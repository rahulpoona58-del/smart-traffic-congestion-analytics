-- Seed data for Smart Traffic Congestion Analytics Platform

-- Insert Cameras
INSERT INTO cameras (name, location, stream_url, status, latitude, longitude, ip_address) VALUES
('MG Road Junction', 'Central Business District', 'rtsp://mock-stream.traffic/camera1', 'active', 12.9716, 77.5946, '192.168.10.101'),
('Silk Board Junction', 'Electronic City Expressway Entrance', 'rtsp://mock-stream.traffic/camera2', 'active', 12.9176, 77.6244, '192.168.10.102'),
('Hebbal Outer Ring Road', 'Airport Highway Intersect', 'rtsp://mock-stream.traffic/camera3', 'active', 13.0358, 77.5978, '192.168.10.103'),
('Indiranagar 100ft Road', 'Commercial and Shopping District', 'rtsp://mock-stream.traffic/camera4', 'active', 12.9784, 77.6408, '192.168.10.104'),
('Koramangala 80ft Road', 'Tech Corridor Link', 'rtsp://mock-stream.traffic/camera5', 'inactive', 12.9352, 77.6245, '192.168.10.105')
ON CONFLICT DO NOTHING;

-- Seed traffic data and vehicle counts for the last 24 hours for MG Road Junction (camera_id=1)
-- Generating diverse traffic density levels to show standard patterns (rush hour spikes, night lows)
DO $$
DECLARE
    cam_id INT;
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
    c_level VARCHAR(50);
    td_id INT;
BEGIN
    FOR cam_id IN 1..4 LOOP
        FOR i IN 0..24 LOOP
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
                base_trucks := 5 + (random() * 8)::INT; -- night trucks
                base_rickshaws := 1 + (random() * 4)::INT;
            ELSE
                base_cars := 10 + (random() * 10)::INT;
                base_bikes := 15 + (random() * 15)::INT;
                base_buses := 2 + (random() * 2)::INT;
                base_trucks := 1 + (random() * 2)::INT;
                base_rickshaws := 8 + (random() * 6)::INT;
            END IF;

            v_total := base_cars + base_bikes + base_buses + base_trucks + base_rickshaws;
            
            -- Calculate weighted density score (PCU equivalent)
            d_score := (base_cars * 1.0 + base_bikes * 0.4 + base_buses * 2.2 + base_trucks * 2.8 + base_rickshaws * 0.8) / 45.0 * 100;
            IF d_score > 100 THEN d_score := 99.5; END IF;

            IF d_score < 30 THEN
                c_level := 'low';
            ELSIF d_score < 60 THEN
                c_level := 'medium';
            ELSIF d_score < 80 THEN
                c_level := 'high';
            ELSE
                c_level := 'critical';
            END IF;

            INSERT INTO traffic_data (camera_id, density_score, congestion_level, vehicle_count, timestamp)
            VALUES (cam_id, d_score, c_level, v_total, t_stamp)
            RETURNING id INTO td_id;

            INSERT INTO vehicle_counts (traffic_data_id, car, bike, bus, truck, rickshaw, timestamp)
            VALUES (td_id, base_cars, base_bikes, base_buses, base_trucks, base_rickshaws, t_stamp);
            
        END LOOP;
    END LOOP;
END $$;

-- Seed Alerts (Incidents)
INSERT INTO alerts (camera_id, type, description, severity, status, timestamp) VALUES
(1, 'stopped_vehicle', 'SUV broke down in the middle lane causing severe tailbacks', 'high', 'active', NOW() - INTERVAL '12 minutes'),
(2, 'wrong_side', 'Two-wheeler detected riding in reverse direction against fast traffic', 'critical', 'active', NOW() - INTERVAL '5 minutes'),
(3, 'sudden_congestion', 'Sudden traffic speed drop of 40% detected within 3 minutes', 'medium', 'resolved', NOW() - INTERVAL '2 hours'),
(4, 'stopped_vehicle', 'Delivery truck stopped near bus stand obstructing transit lane', 'medium', 'active', NOW() - INTERVAL '45 minutes')
ON CONFLICT DO NOTHING;

-- Seed Predictions (LSTM Forecasts for 15, 30, and 60 minutes)
INSERT INTO predictions (camera_id, time_horizon, predicted_density, predicted_congestion_level, timestamp) VALUES
(1, 15, 68.50, 'high', NOW() + INTERVAL '15 minutes'),
(1, 30, 74.20, 'high', NOW() + INTERVAL '30 minutes'),
(1, 60, 52.80, 'medium', NOW() + INTERVAL '60 minutes'),
(2, 15, 82.10, 'critical', NOW() + INTERVAL '15 minutes'),
(2, 30, 88.40, 'critical', NOW() + INTERVAL '30 minutes'),
(2, 60, 91.00, 'critical', NOW() + INTERVAL '60 minutes'),
(3, 15, 38.60, 'medium', NOW() + INTERVAL '15 minutes'),
(3, 30, 42.10, 'medium', NOW() + INTERVAL '30 minutes'),
(3, 60, 48.30, 'medium', NOW() + INTERVAL '60 minutes'),
(4, 15, 45.40, 'medium', NOW() + INTERVAL '15 minutes'),
(4, 30, 59.80, 'medium', NOW() + INTERVAL '30 minutes'),
(4, 60, 72.10, 'high', NOW() + INTERVAL '60 minutes')
ON CONFLICT DO NOTHING;
