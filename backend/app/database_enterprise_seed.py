import os
import sys
import random
from datetime import datetime, timedelta
import psycopg2
from psycopg2.extras import execute_values

# Add path so we can import config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import Config

# List of realistic city locations in Bangalore grouped by Zone
ZONES_CAMERAS = {
    "Central Zone": [
        ("MG Road Junction", 12.9738, 77.6119),
        ("Brigade Road Intersection", 12.9740, 77.6069),
        ("Residency Road Link", 12.9715, 77.6053),
        ("Richmond Circle Flyover", 12.9591, 77.5977),
        ("Corporation Circle Node", 12.9644, 77.5855),
        ("Kubs Park Crossing", 12.9766, 77.5960),
        ("Town Hall Crossing", 12.9632, 77.5815),
        ("Majestic Station Link", 12.9756, 77.5728),
        ("Vidhana Soudha North Gate", 12.9796, 77.5912),
        ("Commercial Street Market Link", 12.9822, 77.6083)
    ],
    "South Zone": [
        ("Silk Board Junction", 12.9176, 77.6244),
        ("Koramangala 80ft Road link", 12.9352, 77.6245),
        ("Koramangala Water Tank Node", 12.9318, 77.6225),
        ("Banashankari Bus Terminal", 12.9254, 77.5738),
        ("Jayanagar 4th Block Node", 12.9284, 77.5914),
        ("JP Nagar 15th Cross link", 12.9090, 77.5905),
        ("BTM Layout Udupi Garden Junction", 12.9157, 77.6102),
        ("South End Circle", 12.9372, 77.5802),
        ("Dairy Circle Underpass", 12.9427, 77.6009),
        ("HSR Layout Sector 1 Intersection", 12.9118, 77.6499)
    ],
    "North Zone": [
        ("Hebbal Flyover", 13.0358, 77.5978),
        ("Yeshwanthpur Toll Gate", 13.0234, 77.5694),
        ("Malleswaram 8th Temple Link", 13.0034, 77.5714),
        ("RT Nagar Police Station Link", 13.0182, 77.5944),
        ("Sanjay Nagar Main Road Crossing", 13.0322, 77.5784),
        ("Yelahanka Police Station Node", 13.0994, 77.5925),
        ("Peenya Industrial Area link", 13.0285, 77.5195),
        ("Sadashivanagar Canopy Crossing", 12.9972, 77.5794),
        ("Mathikere Main Road Underpass", 13.0305, 77.5609),
        ("Gorguntepalya Crossing", 13.0285, 77.5401)
    ],
    "East Zone": [
        ("Indiranagar 100ft Road link", 12.9784, 77.6408),
        ("Whitefield Main Road Crossing", 12.9698, 77.7499),
        ("Electronic City Phase 1 Express Entrance", 12.8489, 77.6603),
        ("Marathahalli Innovative multiplex Link", 12.9522, 77.6994),
        ("HAL Road Crossing", 12.9582, 77.6444),
        ("Varthur Kodi intersection", 12.9557, 77.7335),
        ("Outer Ring Road Bellandur Flyover", 12.9274, 77.6789),
        ("K R Puram Hanging Bridge Link", 13.0006, 77.6749),
        ("Mahadevapura Metro Link", 12.9912, 77.6942),
        ("Hoodi Circle Node", 12.9918, 77.7169)
    ],
    "West Zone": [
        ("Airport Road Crossing", 12.9592, 77.6609),
        ("Vijayanagar Metro Crossing", 12.9692, 77.5354),
        ("Rajajinagar 1st Block Crossing", 12.9915, 77.5562),
        ("Mysore Road Goplan Mall Link", 12.9515, 77.5369),
        ("Nagarbhavi 12th Block Node", 12.9715, 77.5109),
        ("Kengeri Satellite Town Crossing", 12.9152, 77.4815),
        ("Chandra Layout Crossing", 12.9614, 77.5255),
        ("Magadi Road Toll Gate", 12.9791, 77.5309),
        ("Basaveshwaranagar 80ft Road link", 12.9872, 77.5399),
        ("Katriguppe Circle", 12.9262, 77.5459)
    ]
}

def seed_enterprise_data():
    print("=== ENTERPRISE SEEDER STARTING ===")
    
    # Connect directly to Postgres
    try:
        conn = psycopg2.connect(Config.DATABASE_URL)
        conn.autocommit = True
        cur = conn.cursor()
    except Exception as e:
        # Fallback to localhost if inside code-server environment
        try:
            local_url = Config.DATABASE_URL.replace("@db:", "@localhost:").replace("//db", "//localhost")
            conn = psycopg2.connect(local_url)
            conn.autocommit = True
            cur = conn.cursor()
        except Exception as local_e:
            print(f"Failed to connect to database: {e} | {local_e}")
            sys.exit(1)

    print("Connected to PostgreSQL successfully.")

    # Drop existing tables to perform a clean consolidated database upgrade
    print("Dropping old table structures to execute schema migration...")
    cur.execute("DROP TABLE IF EXISTS vehicle_counts, alerts, predictions, reports, traffic_data, cameras CASCADE;")
    
    # Read and run schema.sql
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    schema_path = os.path.join(base_dir, "database", "schema.sql")
    print(f"Reading schema definition from {schema_path}...")
    with open(schema_path, 'r') as f:
        schema_sql = f.read()
    cur.execute(schema_sql)
    print("Database Schema migrated successfully.")

    # 2. Insert 50 cameras
    print("Seeding 50 cameras distributed in 5 zones...")
    camera_ids = []
    camera_insert_query = """
        INSERT INTO cameras (name, location, zone, stream_url, status, latitude, longitude, ip_address, uptime)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
    """
    
    cam_counter = 1
    for zone, locations in ZONES_CAMERAS.items():
        for name, lat, lng in locations:
            # Random status and uptime
            status = 'active' if cam_counter % 12 != 0 else 'inactive'
            uptime = float(round(96.0 + random.random() * 3.8, 2)) if status == 'active' else 0.0
            ip_address = f"192.168.10.{100 + cam_counter}"
            stream_url = f"rtsp://enterprise-stream.traffic/camera{cam_counter}"
            
            cur.execute(camera_insert_query, (
                name,
                f"{zone.split(' ')[0]} Sector {cam_counter % 3 + 1}",
                zone,
                stream_url,
                status,
                lat,
                lng,
                ip_address,
                uptime
            ))
            cam_id = cur.fetchone()[0]
            camera_ids.append((cam_id, name, zone, status))
            cam_counter += 1

    print(f"Successfully seeded {len(camera_ids)} cameras in PostgreSQL.")

    # 3. Generate 100,000+ traffic logs
    # Spanning last 12 months (365 days)
    # We write 6 records per day for each of the 50 cameras -> 50 * 365 * 6 = 109,500 records
    print("Generating 109,500 realistic traffic records over 12 months...")
    
    start_time = datetime.now() - timedelta(days=365)
    records_to_insert = []
    
    # Pre-calculate speed bounds per congestion load
    # Low: 60-80 km/h, Medium: 40-60 km/h, High: 15-30 km/h, Critical: 3-10 km/h
    
    batch_count = 0
    total_inserted = 0
    
    # 12-month calendar loop (inclusive of today)
    now_ts = datetime.now()
    for day in range(366):
        current_date = start_time + timedelta(days=day)
        is_weekend = current_date.weekday() in (5, 6) # Sat/Sun
        month = current_date.month
        
        # Seasonal factors: Monsoon season (June to September) slows down speeds, increases congestion
        is_monsoon = month in (6, 7, 8, 9)
        
        # 6 daily intervals (0, 4, 8, 12, 16, 20)
        for hour in [0, 4, 8, 12, 16, 20]:
            timestamp = current_date.replace(hour=hour, minute=0, second=0, microsecond=0)
            if timestamp > now_ts:
                continue
            
            # Determine base volumes based on hour
            # Peak hours: 8 AM, 12 PM, 4 PM, 8 PM (mapped to intervals)
            is_peak = hour in (8, 12, 16, 20)
            
            for cam_id, name, zone, status in camera_ids:
                if status == 'inactive':
                    continue
                
                # Dynamic factors per zone
                zone_multiplier = 1.0
                if "Central" in zone: zone_multiplier = 1.25
                elif "South" in zone: zone_multiplier = 1.15
                elif "North" in zone: zone_multiplier = 1.0
                else: zone_multiplier = 0.85
                
                # Base vehicle parameters
                if is_peak:
                    base_car = int(random.randint(15, 35) * zone_multiplier)
                    base_bike = int(random.randint(25, 55) * zone_multiplier)
                    base_bus = int(random.randint(2, 6) * zone_multiplier)
                    base_truck = int(random.randint(0, 3) * zone_multiplier)
                    base_rickshaw = int(random.randint(10, 25) * zone_multiplier)
                elif hour == 0: # Night
                    base_car = int(random.randint(2, 7) * zone_multiplier)
                    base_bike = int(random.randint(3, 9) * zone_multiplier)
                    base_bus = 0
                    base_truck = int(random.randint(5, 12) * zone_multiplier) # High commercial trucks at night
                    base_rickshaw = int(random.randint(1, 4) * zone_multiplier)
                else: # Regular day
                    base_car = int(random.randint(8, 16) * zone_multiplier)
                    base_bike = int(random.randint(12, 28) * zone_multiplier)
                    base_bus = int(random.randint(1, 3) * zone_multiplier)
                    base_truck = int(random.randint(1, 2) * zone_multiplier)
                    base_rickshaw = int(random.randint(4, 12) * zone_multiplier)
                    
                # Weekend discount (Sat/Sun reduce traffic by 25%)
                if is_weekend:
                    base_car = int(base_car * 0.75)
                    base_bike = int(base_bike * 0.80)
                    base_bus = int(base_bus * 0.50)
                    base_rickshaw = int(base_rickshaw * 0.70)
                
                # Season/Monsoon increment
                if is_monsoon:
                    base_car = int(base_car * 1.1)
                    base_bike = int(base_bike * 0.9) # less bikes in rain
                    base_rickshaw = int(base_rickshaw * 1.15)
                
                vehicle_count = base_car + base_bike + base_bus + base_truck + base_rickshaw
                
                # Congestion score calculation based on weighted passenger car units (PCU)
                # PCU weights: Car=1.0, Bike=0.4, Bus=2.2, Truck=2.8, Rickshaw=0.8
                pcu_units = (base_car * 1.0) + (base_bike * 0.45) + (base_bus * 2.5) + (base_truck * 3.0) + (base_rickshaw * 0.8)
                
                # Max scale capacity is 45 units
                congestion_score = float(round(min(99.9, (pcu_units / 45.0) * 100.0), 2))
                
                # Base speed drops as congestion increases
                if congestion_score > 80.0:
                    average_speed = float(round(4.0 + random.random() * 6.0, 2)) # Critical bottleneck (4-10 km/h)
                elif congestion_score > 60.0:
                    average_speed = float(round(12.0 + random.random() * 12.0, 2)) # High (12-24 km/h)
                elif congestion_score > 30.0:
                    average_speed = float(round(28.0 + random.random() * 15.0, 2)) # Medium (28-43 km/h)
                else:
                    average_speed = float(round(50.0 + random.random() * 18.0, 2)) # Low (50-68 km/h)
                
                # Monsoon further decreases speeds
                if is_monsoon:
                    average_speed = float(round(average_speed * 0.85, 2))
                
                # 0.4% chance of active accident/incident
                incident_flag = False
                if random.random() < 0.004:
                    incident_flag = True
                    congestion_score = float(round(min(99.9, congestion_score * 1.4), 2))
                    average_speed = float(round(3.0 + random.random() * 4.0, 2)) # slow down to crawls
                    
                records_to_insert.append((
                    cam_id,
                    timestamp,
                    vehicle_count,
                    base_car,
                    base_bike,
                    base_bus,
                    base_truck,
                    base_rickshaw,
                    congestion_score,
                    average_speed,
                    incident_flag
                ))
                
                # Batch inserts of 10,000 to keep it extremely fast
                if len(records_to_insert) >= 10000:
                    insert_query = """
                        INSERT INTO traffic_data (camera_id, timestamp, vehicle_count, car_count, bike_count, bus_count, truck_count, auto_rickshaw_count, congestion_score, average_speed, incident_flag)
                        VALUES %s
                    """
                    execute_values(cur, insert_query, records_to_insert)
                    total_inserted += len(records_to_insert)
                    print(f"Batch inserted {total_inserted}/109,500 records...")
                    records_to_insert = []
                    
    # Insert remaining records
    if records_to_insert:
        insert_query = """
            INSERT INTO traffic_data (camera_id, timestamp, vehicle_count, car_count, bike_count, bus_count, truck_count, auto_rickshaw_count, congestion_score, average_speed, incident_flag)
            VALUES %s
        """
        execute_values(cur, insert_query, records_to_insert)
        total_inserted += len(records_to_insert)
        
    print(f"=== DATABASE SEEDING COMPLETED! Total records inserted: {total_inserted} ===")
    
    # 4. Generate historical alerts for last 2 days
    print("Generating active and resolved alerts...")
    alerts_inserts = []
    alert_types = [
        ('accident', 'Multi-vehicle collision blocking 2 lanes', 'critical'),
        ('wrong_side', 'Motorcycle detected riding counter-flow', 'high'),
        ('camera_offline', 'Surveillance feed connection timeout logged', 'medium'),
        ('sudden_congestion', 'Sudden velocity drop of 60% logged within 2 mins', 'high'),
        ('ambulance_detection', 'Emergency transit priority response activated: priority clearing requested', 'critical')
    ]
    
    for _ in range(30):
        cam_id, name, zone, status = random.choice(camera_ids)
        if status == 'inactive': continue
        a_type, desc, severity = random.choice(alert_types)
        a_status = 'resolved' if random.random() < 0.75 else 'active'
        a_time = datetime.now() - timedelta(hours=random.randint(1, 48))
        alerts_inserts.append((
            cam_id, a_type, f"{desc} near {name}", severity, a_status, a_time
        ))
        
    execute_values(cur, "INSERT INTO alerts (camera_id, type, description, severity, status, timestamp) VALUES %s", alerts_inserts)
    print("Historical alerts generated successfully.")
    
    cur.close()
    conn.close()
    print("Database connection closed cleanly.")

if __name__ == '__main__':
    seed_enterprise_data()
