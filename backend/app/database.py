import os
import time
import psycopg2
from psycopg2 import pool
import bcrypt
from app.config import Config

class DatabaseManager:
    def __init__(self):
        self.pool = None
        self._initialize_pool()

    def _initialize_pool(self):
        retries = 10
        delay = 2
        
        # Test if Docker host "db" is resolvable
        import socket
        db_resolvable = False
        try:
            socket.gethostbyname('db')
            db_resolvable = True
        except socket.gaierror:
            db_resolvable = False

        # Determine URLs to try (primary config URL, then localhost fallback)
        urls_to_try = []
        
        if db_resolvable:
            urls_to_try.append(Config.DATABASE_URL)
            if "@db:" in Config.DATABASE_URL or "//db" in Config.DATABASE_URL:
                local_url = Config.DATABASE_URL.replace("@db:", "@localhost:").replace("//db", "//localhost")
                urls_to_try.append(local_url)
        else:
            # Running locally outside Docker, prioritize localhost
            if "@db:" in Config.DATABASE_URL or "//db" in Config.DATABASE_URL:
                local_url = Config.DATABASE_URL.replace("@db:", "@localhost:").replace("//db", "//localhost")
                urls_to_try.append(local_url)
            urls_to_try.append(Config.DATABASE_URL)

        last_error = None
        for connection_url in urls_to_try:
            print(f"Attempting to establish database connection pool with: {connection_url.split('@')[-1]}")
            
            for attempt in range(retries):
                try:
                    # ThreadedConnectionPool is safer for multi-threaded Flask apps
                    self.pool = psycopg2.pool.ThreadedConnectionPool(
                        minconn=1,
                        maxconn=20,
                        dsn=connection_url
                    )
                    print(f"Database Connection Pool initialized successfully using {connection_url.split('@')[-1]}.")
                    return
                except psycopg2.OperationalError as e:
                    err_msg = str(e)
                    last_error = e
                    
                    # Check if database "traffic" does not exist (Error code 3D000 in PG)
                    if "does not exist" in err_msg or "database \"traffic\"" in err_msg:
                        print("Database 'traffic' does not exist. Initiating automatic boot creation...")
                        try:
                            # Parse base credentials pointing to default 'postgres' database
                            base_url = connection_url.rsplit('/', 1)[0] + '/postgres'
                            temp_conn = psycopg2.connect(base_url)
                            temp_conn.autocommit = True
                            temp_cursor = temp_conn.cursor()
                            
                            temp_cursor.execute("CREATE DATABASE traffic")
                            print("Database 'traffic' created successfully on host.")
                            
                            temp_cursor.close()
                            temp_conn.close()
                            
                            # Resume attempts with freshly created DB
                            continue
                        except Exception as create_err:
                            print(f"Database auto-creation failed: {create_err}")
                            break
                            
                    print(f"Connection attempt {attempt+1}/{retries} failed: {e}. Retrying in {delay}s...")
                    time.sleep(delay)
                    
        raise RuntimeError(f"Could not connect to PostgreSQL: {last_error}. Terminating.")

    def get_connection(self):
        if self.pool is None:
            self._initialize_pool()
        return self.pool.getconn()

    def put_connection(self, conn):
        if self.pool and conn:
            self.pool.putconn(conn)

    def execute_query(self, query, params=None, fetch=False, commit=True):
        """
        Executes a single query and returns results if fetch=True
        """
        conn = self.get_connection()
        cursor = None
        result = None
        try:
            cursor = conn.cursor()
            cursor.execute(query, params or ())
            
            if fetch:
                result = cursor.fetchall()
                
            if commit:
                conn.commit()
        except Exception as e:
            conn.rollback()
            print(f"Database Query Error: {e}")
            raise e
        finally:
            if cursor:
                cursor.close()
            self.put_connection(conn)
            
        return result

    def execute_non_query(self, query, params=None):
        return self.execute_query(query, params, fetch=False, commit=True)

    def run_migrations_and_seed(self):
        """
        Reads schema and seed sql files, executes them,
        and creates default users if they do not exist yet.
        """
        print("Starting Database Schema Migration...")
        
        # Paths to SQL files
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        schema_path = os.path.join(base_dir, "database", "schema.sql")
        seed_path = os.path.join(base_dir, "database", "seed.sql")
        
        # 1. Run Schema
        if os.path.exists(schema_path):
            with open(schema_path, 'r') as f:
                schema_sql = f.read()
            self.execute_non_query(schema_sql)
            print("Database Schema migrated successfully.")
        else:
            print(f"Warning: Schema file not found at {schema_path}")

        # 2. Database connection verification and legacy profile purge
        print("[DB] Verifying database connection pool and users table...")
        self.execute_non_query(
            "DELETE FROM users WHERE email IN (%s, %s, %s, %s)",
            ("admin@traffic.control", "operator@traffic.control", "admin@example.com", "operator@example.com")
        )
        print("[DB] Legacy demo profiles purged successfully from PostgreSQL.")

        # Check and seed owner account automatically if it does not exist
        print(f"[DB] Checking if OWNER account ({Config.OWNER_EMAIL}) exists in database...")
        check_owner = self.execute_query("SELECT id FROM users WHERE email = %s", (Config.OWNER_EMAIL,), fetch=True)
        if not check_owner:
            print(f"[DB] OWNER account not found. Automatically seeding {Config.OWNER_EMAIL}...")
            # Hash password using bcrypt
            owner_pw_hash = bcrypt.hashpw(Config.OWNER_PASSWORD.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            # Insert Owner
            self.execute_non_query(
                "INSERT INTO users (email, password_hash, name, role) VALUES (%s, %s, %s, %s)",
                (Config.OWNER_EMAIL, owner_pw_hash, "System Owner", "owner")
            )
            print(f"[DB] OWNER account seeded successfully ({Config.OWNER_EMAIL}).")
        
        # Verify owner record exists in database
        verify_owner = self.execute_query("SELECT email, role FROM users WHERE email = %s", (Config.OWNER_EMAIL,), fetch=True)
        if verify_owner:
            print(f"[DB] Verified: OWNER record exists in database. Email: {verify_owner[0][0]}, Role: {verify_owner[0][1]}.")
        else:
            print("[DB] CRITICAL error: OWNER record could not be found or seeded!")
        
        # 3. Check and Seed other database entities
        cameras = self.execute_query("SELECT id FROM cameras LIMIT 1", fetch=True)
        if not cameras:
            if os.path.exists(seed_path):
                print("No cameras detected. Seeding cameras, traffic logs, alerts, and predictions...")
                with open(seed_path, 'r') as f:
                    seed_sql = f.read()
                self.execute_non_query(seed_sql)
                print("Seed data applied successfully.")
            else:
                print(f"Warning: Seed file not found at {seed_path}")
        else:
            print("Database already contains records. Seeding skipped.")

# Singleton instance
db = DatabaseManager()
