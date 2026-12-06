# Install guide (Windows 10/11)

## 1. Prerequisites
- PostgreSQL 18 (installer includes pgAdmin). Remember the `postgres` password.
- [uv](https://docs.astral.sh/uv/) (Python package manager). It installs Python 3.12+ for you.
- Git (only to clone).

## 2. Get the code
```
git clone <your-repository-url> C:\Projects\CropYield
cd C:\Projects\CropYield
```
Keep one copy only (`C:\Projects\CropYield`). Two copies cause "file not found" confusion.

## 3. Create the database (pgAdmin, as `postgres`)
1. Create database `crop_yield_db`.
2. Create the application login (no superuser, no create-db):
   ```sql
   CREATE ROLE cropyield_app LOGIN PASSWORD 'choose-a-strong-password';
   ```
3. Load the schema: open a Windows terminal in the project folder and run (it asks for the `postgres` password):
   ```
   "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d crop_yield_db -f database\sql\01_schema.sql
   ```
   `01_schema.sql` creates the schema `cropyield`: 11 tables, constraints, indexes, the three reporting views, `fn_calculate_actual_yield`,
   `sp_record_harvest`, the validation triggers and the permissions for `cropyield_app`. It holds structure only, no data.
   Load the reference data next (districts, crops, varieties, seasons), otherwise the pick-lists are empty:
   ```
   "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d crop_yield_db -f database\sql\02_reference_data.sql
   ```
4. Run `database\sql\harden_app_privileges.sql` (pgAdmin Query Tool as `postgres`; safe to re-run). It removes DELETE and view-write rights from `cropyield_app`.
5. Optional: run `database\sql\demo_data.sql` for the marked "(Demo)" records (`remove_demo_data.sql` removes only those).

## 4. Configure
```
copy .env.example .env
notepad .env        # set PGPASSWORD to the cropyield_app password
```
Keep `PGUSER=cropyield_app`. Do not use `postgres` for the application.

## 5. Install and check
```
uv sync
uv run python check_db.py      # read-only: shows server, user, schema and row counts
uv run python app.py
```
The header chip must read **Connected | crop_yield_db as cropyield_app**.

## 6. Verify (optional but recommended)
```
uv run python tests/verify_8_9.py
uv run python tests/verify_crops.py
```
Each ends with `RESULT: N passed, 0 failed` and saves a log in `logs/`.

## Troubleshooting
| Symptom | Cause / fix |
|---|---|
| "Cannot reach PostgreSQL" | The service is stopped: start `postgresql-x64-18` in services.msc |
| "Login failed" | Wrong `PGPASSWORD` in `.env` |
| "Database was not found" | `PGDATABASE` wrong or database not created |
| `can't open file ...tests\verify_x.py` | You are in the wrong folder; `cd C:\Projects\CropYield` |
| Qt font warning in the console | Harmless on Windows |
