-- PostgreSQL Database Schema for Smart Traffic Congestion Analytics Platform (Enterprise Edition)

-- 1. Users table for Authentication and RBAC
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    name VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'operator', -- 'owner', 'operator'
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 2. Cameras table (surveillance nodes)
CREATE TABLE IF NOT EXISTS cameras (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    location VARCHAR(255) NOT NULL,
    zone VARCHAR(50) NOT NULL DEFAULT 'Central', -- 'North', 'South', 'East', 'West', 'Central'
    stream_url VARCHAR(500),
    status VARCHAR(50) NOT NULL DEFAULT 'active', -- 'active', 'inactive'
    latitude DECIMAL(9,6),
    longitude DECIMAL(9,6),
    ip_address VARCHAR(45),
    uptime DECIMAL(5,2) DEFAULT 99.5, -- percentage (e.g. 99.85)
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 3. Traffic Data (consolidated metrics logging)
CREATE TABLE IF NOT EXISTS traffic_data (
    id SERIAL PRIMARY KEY,
    camera_id INTEGER REFERENCES cameras(id) ON DELETE CASCADE,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    vehicle_count INTEGER NOT NULL DEFAULT 0,
    car_count INTEGER NOT NULL DEFAULT 0,
    bike_count INTEGER NOT NULL DEFAULT 0,
    bus_count INTEGER NOT NULL DEFAULT 0,
    truck_count INTEGER NOT NULL DEFAULT 0,
    auto_rickshaw_count INTEGER NOT NULL DEFAULT 0,
    congestion_score DECIMAL(5,2) NOT NULL DEFAULT 0.00, -- 0.00 to 100.00
    average_speed DECIMAL(5,2) NOT NULL DEFAULT 50.00, -- average speed in km/h
    incident_flag BOOLEAN DEFAULT FALSE
);

-- 4. Predictions (LSTM forecasts)
CREATE TABLE IF NOT EXISTS predictions (
    id SERIAL PRIMARY KEY,
    camera_id INTEGER REFERENCES cameras(id) ON DELETE CASCADE,
    time_horizon INTEGER NOT NULL, -- 15, 30, 60, 1440 minutes
    predicted_density DECIMAL(5,2) NOT NULL, -- predicted congestion score
    predicted_congestion_level VARCHAR(50) NOT NULL,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 5. Alerts (incident alarms)
CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    camera_id INTEGER REFERENCES cameras(id) ON DELETE CASCADE,
    type VARCHAR(100) NOT NULL, -- 'accident', 'stopped_vehicle', 'wrong_side', 'illegal_parking', 'sudden_congestion', 'camera_offline'
    description TEXT NOT NULL,
    severity VARCHAR(50) NOT NULL, -- 'low', 'medium', 'high', 'critical'
    status VARCHAR(50) NOT NULL DEFAULT 'active', -- 'active', 'resolved'
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 6. Reports (PDF, Excel, CSV index files)
CREATE TABLE IF NOT EXISTS reports (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    title VARCHAR(255) NOT NULL,
    type VARCHAR(50) NOT NULL, -- 'daily', 'weekly', 'monthly'
    filepath VARCHAR(500),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for lightning-fast enterprise query lookups
CREATE INDEX IF NOT EXISTS idx_traffic_data_camera_timestamp ON traffic_data(camera_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_traffic_data_timestamp ON traffic_data(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_camera_status ON alerts(camera_id, status);
CREATE INDEX IF NOT EXISTS idx_predictions_camera_horizon ON predictions(camera_id, time_horizon);
