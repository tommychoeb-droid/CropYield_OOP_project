# CropYield: OOP application + Database Systems database (integration)

Two course projects share one system:

| Project | Course | What it provides |
|---|---|---|
| `CropYield (2).py` (original) | PROG211 OOP | Classes, GUI, validation. Stores records in its **own** flat table `crop_records` |
| `CropYield/` | DCOMP 114 Database Systems | The PostgreSQL database `crop_yield_db`, schema `cropyield` (11 tables, 3 views, procedure, triggers, least privilege) and a second desktop app |
| `CropYield_integrated.py` (new) | both | The OOP application, with **only its repository class replaced**, so it reads and writes the shared database |

The original file is untouched. The integrated file differs only in section 5 (DATABASE): `CropRecord`, the inheritance classes, the assessments and the whole GUI are the same.
That is what a repository class is for: the rest of the program does not know how the data is stored.

## How one OOP record maps to the database
| OOP `CropRecord` field | Database |
|---|---|
| farmer, farm | `farmers`, `farms` (found by name, created if new) |
| district | `districts` (must exist) |
| (no plot name in the OOP form) | one plot called "Main plot" per farm and district; soil is stored on it |
| season, planting date, rainfall | `seasons` + `production_cycles` (one cycle per plot and season; the start date moves earlier if needed) |
| crop, variety | `crops`, `crop_varieties` (created if new) |
| area, target yield, water, system, fertilizer, pest notes, notes | `crop_plantings` |
| harvest date, production (kg) | `production_records`, written only by the stored procedure `sp_record_harvest` |
| actual yield | calculated by the OOP class and by the database view; both give the same value |

## Rules that now come from the database
- Planting date inside the cycle; harvest date not before planting or after the cycle end; harvested area not above planted area (database triggers).
- One harvest per planting. An existing harvest **cannot be edited** (the database project's rule); the other fields can.
- **Delete is refused.** The shared database keeps history, and the application login `cropyield_app` has no DELETE right. (The original single-table version really deletes.)
- 0 kg = harvested, failed crop (yield 0). No production = not harvested. Same meaning as in the database project.
- The app logs in as `cropyield_app`, never `postgres`.

## Run it
1. PostgreSQL running, with `crop_yield_db` created from the Database Systems scripts (see below).
2. Copy `.env.example` from the database project to `.env` **next to `CropYield_integrated.py`** and set `PGPASSWORD` (user `cropyield_app`). `.env` is ignored by git; never commit it.
3. `py -m pip install PyQt6 psycopg2-binary` (or use the project's uv environment).
4. `py CropYield_integrated.py` - the header should say PostgreSQL connected. Check: `py verify_integration.py` ends with `RESULT: 12 passed, 0 failed` and keeps nothing.

## IMPORTANT: the database does not travel through GitHub
GitHub stores code and SQL scripts, not a running database. Anyone who wants to run the integrated app (partner, lecturer) needs their own PostgreSQL and must rebuild the database from the scripts:
```
psql -U postgres -c "CREATE DATABASE crop_yield_db"
psql -U postgres -c "CREATE ROLE cropyield_app LOGIN PASSWORD '...'"
psql -U postgres -d crop_yield_db -f CropYield/database/sql/01_schema.sql
psql -U postgres -d crop_yield_db -f CropYield/database/sql/02_reference_data.sql
psql -U postgres -d crop_yield_db -f CropYield/database/sql/harden_app_privileges.sql
psql -U postgres -d crop_yield_db -f CropYield/database/sql/demo_data.sql      (optional sample data)
```
For the presentation each student runs the app on the machine that has the database.

## Not covered / limits
- A second plot on the same farm cannot be expressed in the OOP form (it has no plot name); everything goes to "Main plot".
- Rainfall is stored per cycle in the database, so two records in the same farm and season share one rainfall value (the first one entered).
- Verified with `verify_integration.py` (12 checks, rolled back). The GUI screens were loaded offscreen; click through them once by hand and keep screenshots.

