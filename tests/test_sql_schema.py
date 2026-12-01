import os
import re

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCHEMA_PATH = os.path.join(REPO_ROOT, "database", "schema.sql")
SEED_PATH = os.path.join(REPO_ROOT, "database", "seed.sql")


def test_schema_and_seed_files_exist():
    assert os.path.exists(SCHEMA_PATH)
    assert os.path.exists(SEED_PATH)


def test_seed_references_only_defined_tables_and_columns():
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()
    with open(SEED_PATH, "r", encoding="utf-8") as f:
        seed_sql = f.read()

    # Extract table names from schema.sql
    defined_tables = set(
        re.findall(r"CREATE TABLE IF NOT EXISTS\s+([a-zA-Z_][a-zA-Z0-9_]*)", schema_sql)
    )
    assert {"users", "cameras", "traffic_data", "predictions", "alerts", "reports"}.issubset(defined_tables)

    # Every INSERT INTO <table> in seed.sql must exist in schema.sql
    seeded_tables = set(re.findall(r"INSERT INTO\s+([a-zA-Z_][a-zA-Z0-9_]*)", seed_sql))
    assert seeded_tables.issubset(defined_tables), f"Seed references undefined tables: {seeded_tables - defined_tables}"

    # traffic_data columns in schema must include congestion_score and vehicle breakdown columns
    assert "congestion_score" in schema_sql
    assert "auto_rickshaw_count" in schema_sql
    assert "density_score" not in seed_sql or "traffic_data (camera_id, density_score" not in seed_sql
