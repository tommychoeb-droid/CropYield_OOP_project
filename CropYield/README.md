# CropYield

Crop production and yield management for smallholder farms: a desktop application (PyQt6) on a PostgreSQL database.
It records farmers, farms, plots, production cycles, plantings and harvests, and reports production and yield by crop,
district, season, farmer and farm, with CSV and JSON export.

## What it does
| Area | Screens |
|---|---|
| Overview | Dashboard: weighted yield, totals, harvest progress, production by crop / district / season |
| Registry | Farmers, Farms, Plots, Crops and varieties |
| Production | Cycles and plantings, Harvests (recorded through the `sp_record_harvest` stored procedure) |
| Analysis | Reports (11 reports, filters, preview, Export CSV / JSON) |

## Rules the system enforces
- **Yield uses the actual harvested area**; grouped yield is a *weighted* yield (total tonnes / total actual hectares), never an average of yields.
- **Not harvested is not zero**: a planting with no production record is `NOT HARVESTED` (blank in exports); a recorded 0 kg is `HARVESTED - ZERO PRODUCTION` (0).
- One harvest per planting; planting dates inside the cycle; harvest date not before planting or after the cycle end; harvested area not above planted area.
- **Nothing is deleted.** Records are made inactive; history, reports and totals keep them. The application login has no DELETE right.
- Intercropping and several cycles per plot per season are allowed.

## Quick start (Windows)
1. Install PostgreSQL 18 and [uv](https://docs.astral.sh/uv/).
2. Create the database and load the schema scripts (see `docs/INSTALL_GUIDE.md`), then run `database/sql/harden_app_privileges.sql` as the admin login.
3. Copy `.env.example` to `.env` and set `PGPASSWORD` for the `cropyield_app` login.
4. `uv sync`, then `uv run python check_db.py`, then `uv run python app.py`.

Full steps: [docs/INSTALL_GUIDE.md](docs/INSTALL_GUIDE.md). Using the app: [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## Verification
Every milestone has a script that runs on the real database inside a transaction that is rolled back (nothing is kept):

```
uv run python tests/verify_8_5.py --no-ui   # registry            uv run python tests/verify_8_9.py    # reports, exports
uv run python tests/verify_8_6.py           # cycles, plantings   uv run python tests/verify_8_10.py   # errors, logging, transactions
uv run python tests/verify_8_7.py           # harvests            uv run python tests/verify_crops.py  # crops, varieties
uv run python tests/verify_8_8.py           # dashboard           uv run python tests/verify_8_4.py    # least privilege
```
Results and logs are in `docs/evidence/`; the formal register is `docs/qa/QA_TEST_REGISTER.csv`.

## Project layout
```
app.py  check_db.py  pyproject.toml  .env.example
config/        settings (reads .env; password hidden from repr)
database/      connection + transactions, error translation, sql/ scripts
repositories/  all SQL (parameterised): registry, production, crops, reports
services/      export_service (CSV/JSON)
ui/            PyQt6 screens, forms, theme
tests/         verify_* scripts and smoke_ui
docs/          install, user guide, architecture, evidence, QA register, report outline
```

## Security notes
Least-privilege login (`cropyield_app`: SELECT/INSERT/UPDATE only); every query uses `%s` parameters; report filters come from a whitelist;
CSV export guards against spreadsheet formula injection; technical errors go to `logs/cropyield.log`, users see plain sentences;
the password is read from `.env` only. **Never commit `.env`.**

## Demo data
`database/sql/demo_data.sql` adds clearly marked "(Demo)" records; `database/sql/remove_demo_data.sql` removes only those. The Dashboard shows a banner while demo data is loaded.
