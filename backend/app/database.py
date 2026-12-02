import logging
import os
import socket
import time
import bcrypt
import psycopg2
from psycopg2 import pool
from app.config import Config

logger = logging.getLogger("traffic.database")


class DatabaseManager:
    def __init__(self):
        self.pool = None
        self._initialize_pool()

    def _initialize_pool(self):
        retries = 10
        delay = 2

        db_resolvable = False
        try:
            socket.gethostbyname("db")
            db_resolvable = True
        except socket.gaierror:
            db_resolvable = False

        urls_to_try = []
        if db_resolvable:
            urls_to_try.append(Config.DATABASE_URL)
            if "@db:" in Config.DATABASE_URL or "//db" in Config.DATABASE_URL:
                urls_to_try.append(
                    Config.DATABASE_URL.replace("@db:", "@localhost:").replace("//db", "//localhost")
                )
        else:
            if "@db:" in Config.DATABASE_URL or "//db" in Config.DATABASE_URL:
                urls_to_try.append(
                    Config.DATABASE_URL.replace("@db:", "@localhost:").replace("//db", "//localhost")
                )
            urls_to_try.append(Config.DATABASE_URL)

        last_error = None
        for connection_url in urls_to_try:
            safe_target = connection_url.split("@")[-1]
            logger.info("Attempting to establish database connection pool with: %s", safe_target)

            for attempt in range(retries):
                try:
                    self.pool = psycopg2.pool.ThreadedConnectionPool(
                        minconn=1,
                        maxconn=20,
                        dsn=connection_url,
                    )
                    logger.info("Database Connection Pool initialized successfully using %s.", safe_target)
                    return
                except psycopg2.OperationalError as e:
                    err_msg = str(e)
                    last_error = e

                    if "does not exist" in err_msg or 'database "traffic"' in err_msg:
                        logger.info("Target database does not exist. Initiating automatic creation...")
                        try:
                            base_url = connection_url.rsplit("/", 1)[0] + "/postgres"
                            db_name = connection_url.rsplit("/", 1)[1].split("?")[0]
                            temp_conn = psycopg2.connect(base_url)
                            temp_conn.autocommit = True
                            temp_cursor = temp_conn.cursor()
                            temp_cursor.execute(f'CREATE DATABASE "{db_name}"')
                            logger.info("Database '%s' created successfully on host.", db_name)
                            temp_cursor.close()
                            temp_conn.close()
                            continue
                        except Exception as create_err:
                            logger.warning("Database auto-creation failed: %s", create_err)
                            break

                    logger.warning("Connection attempt %d/%d failed: %s. Retrying in %ds...", attempt + 1, retries, e, delay)
                    time.sleep(delay)

        raise RuntimeError(f"Could not connect to PostgreSQL: {last_error}. Terminating.")

    def get_connection(self):
        if self.pool is None:
            self._initialize_pool()
        return self.pool.getconn()

    def put_connection(self, conn):
        if self.pool and conn:
            self.pool.putconn(conn, close=(conn.closed != 0))

    def execute_query(self, query, params=None, fetch=False, commit=True):
        """
        Executes a single SQL query and returns fetched rows if fetch=True.
        """
        conn = self.get_connection()
        cursor = None
        result = None
        try:
            cursor = conn.cursor()
            if params is not None:
                cursor.execute(query, params)
            else:
                cursor.execute(query)

            if fetch:
                result = cursor.fetchall()

            if commit:
                conn.commit()
        except Exception as e:
            if not conn.closed:
                conn.rollback()
            logger.error("Database Query Error: %s", e)
            raise
        finally:
            if cursor:
                cursor.close()
            self.put_connection(conn)

        return result

    def execute_non_query(self, query, params=None):
        return self.execute_query(query, params, fetch=False, commit=True)

    @staticmethod
    def _resolve_sql_path(filename):
        backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        repo_root = os.path.dirname(backend_dir)
        candidates = [
            os.path.join(backend_dir, "database", filename),  # Docker (/app/database/...)
            os.path.join(repo_root, "database", filename),    # Local (repo/database/...)
        ]
        for path in candidates:
            if os.path.exists(path):
                return path
        return candidates[-1]

    def run_migrations_and_seed(self):
        """
        Executes schema.sql, ensures bootstrap owner account exists,
        and runs seed.sql if the cameras table is empty.
        """
        logger.info("Starting Database Schema Migration...")

        schema_path = self._resolve_sql_path("schema.sql")
        seed_path = self._resolve_sql_path("seed.sql")

        if os.path.exists(schema_path):
            with open(schema_path, "r", encoding="utf-8") as f:
                schema_sql = f.read()
            self.execute_non_query(schema_sql)
            logger.info("Database Schema migrated successfully.")
        else:
            logger.warning("Schema file not found at %s", schema_path)

        # Ensure configured owner account exists
        check_owner = self.execute_query(
            "SELECT id FROM users WHERE email = %s",
            (Config.OWNER_EMAIL,),
            fetch=True,
        )
        if not check_owner:
            logger.info("Bootstrap owner account not found. Seeding configured owner (%s)...", Config.OWNER_EMAIL)
            owner_pw_hash = bcrypt.hashpw(
                Config.OWNER_PASSWORD.encode("utf-8"), bcrypt.gensalt()
            ).decode("utf-8")
            self.execute_non_query(
                "INSERT INTO users (email, password_hash, name, role) VALUES (%s, %s, %s, %s)",
                (Config.OWNER_EMAIL, owner_pw_hash, "System Owner", "owner"),
            )
            logger.info("Bootstrap owner account seeded successfully.")

        # Seed cameras and baseline traffic telemetry if cameras table is empty
        cameras = self.execute_query("SELECT id FROM cameras LIMIT 1", fetch=True)
        if not cameras:
            if os.path.exists(seed_path):
                logger.info("No cameras detected. Running baseline seed from %s...", seed_path)
                with open(seed_path, "r", encoding="utf-8") as f:
                    seed_sql = f.read()
                self.execute_non_query(seed_sql)
                logger.info("Seed data applied successfully.")
            else:
                logger.warning("Seed file not found at %s", seed_path)
        else:
            logger.info("Database already contains camera records. Seeding skipped.")


# Singleton instance
db = DatabaseManager()
