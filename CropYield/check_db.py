"""Read-only smoke test.  Run:  uv run python check_db.py
Changes nothing in the database. Never prints the password."""
import logging
import sys

from config.settings import DbSettings
from database.connection import Database
from database.exceptions import AppError

logging.basicConfig(level=logging.WARNING)
settings = DbSettings.from_env()
print(f"Target: {settings.user}@{settings.host}:{settings.port}/{settings.dbname}  schema={settings.schema}")

db = Database(settings)
try:
    db.connect()
    info = db.fetch_one("SELECT version() AS v, current_user AS u, current_schemas(false) AS s")
    print("Server :", info["v"].split(",")[0])
    print("User   :", info["u"], "| search_path:", info["s"])

    n = db.fetch_one("SELECT count(*) AS n FROM information_schema.tables "
                     "WHERE table_schema = %s AND table_type = 'BASE TABLE'", (settings.schema,))["n"]
    print(f"Tables : {n} (expected 11)")

    ident = db.fetch_one("SELECT count(*) AS n FROM information_schema.columns "
                         "WHERE table_schema = %s AND is_identity = 'YES'", (settings.schema,))["n"]
    print(f"Identity PK columns: {ident} (expected 10)")

    for view in ("v_crop_planting_status", "v_actual_yield_by_planting", "v_production_cycle_summary"):
        rows = db.fetch_one(f"SELECT count(*) AS n FROM {view}")["n"]   # fixed constant names, not user input
        print(f"View {view}: {rows} rows")

    proc = db.fetch_one("SELECT count(*) AS n FROM pg_proc WHERE proname = 'sp_record_harvest' "
                        "AND pronamespace = %s::regnamespace", (settings.schema,))["n"]
    print("Procedure sp_record_harvest:", "found" if proc else "MISSING")

    for r in db.fetch_all("SELECT harvest_status, count(*) AS n FROM v_crop_planting_status GROUP BY 1 ORDER BY 1"):
        print("  status:", r["harvest_status"], "->", r["n"])
    print("\nAll checks completed.")
except AppError as e:
    print("FAILED:", e.user_message)
    sys.exit(1)
finally:
    db.close()
