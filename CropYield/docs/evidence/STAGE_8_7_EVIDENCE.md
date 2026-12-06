# Stage 8.7 evidence - harvest recording and sp_record_harvest

Recorded 2026-12-02. Only executed tests are marked PASS.

## Environment
Real machine: Windows, `C:\Projects\CropYield`, PostgreSQL 18.6, `crop_yield_db`, schema `cropyield`, login `cropyield_app`.
Command: `uv run python tests/verify_8_7.py`   Log: `logs\verify_8_7_20261202_084255.log`

## Result on the real database
**20 passed, 0 failed, 1 skipped.** All test rows were rolled back; the database was left unchanged.

| Area | Tests | Status |
|---|---|---|
| Yield function: the 5 documented cases (6000/1.7 = 3.5294, 0/1 = 0, NULL, area 0, negative) | T8.7-01 | PASS |
| New planting is NOT HARVESTED: awaiting list, no production record, no yield | T8.7-02 | PASS |
| Harvest via `CALL sp_record_harvest`: HARVESTED, yield 3.5294 from ACTUAL area 1.7 ha (planted-area yield would be 3.0); database notice "Harvest record created successfully. Production ID: 45, Planting ID: 116" | T8.7-03 | PASS |
| Notes trimmed; blank notes stored as NULL | T8.7-04 | PASS |
| Zero-kilogram harvest = HARVESTED - ZERO PRODUCTION, yield 0.0000, not in the awaiting list | T8.7-05 | PASS |
| The three statuses stay distinct side by side | T8.7-06 | PASS |
| Second harvest for a planting refused ("A harvest has already been recorded for this planting."); first record unchanged | T8.7-07 | PASS |
| Negative production refused; zero/negative harvested area refused | T8.7-08, 09 | PASS |
| Harvest before planting date refused ("Harvest date cannot be before planting date.") | T8.7-10 | PASS |
| Harvest after cycle end refused; harvest ON the end date accepted | T8.7-11 | PASS |
| Harvested area above planted area refused ("Actual harvested area (2.001) cannot exceed planted area (2.000 hectares)."); equal accepted | T8.7-12 | PASS |
| Missing planting gives a clear message ("Crop planting -1 does not exist.") | T8.7-13 | PASS |
| Failed attempts store nothing and the planting can still be harvested correctly | T8.7-14 | PASS |
| No code writes to `production_records` directly; harvests only through `CALL sp_record_harvest` | T8.7-15 | PASS |
| Weighted yield = total tonnes / total actual area: 1.4 t/ha, not the simple average 3.125 | T8.7-16 | PASS |
| Cycle pending count falls as harvests are recorded; Awaiting / Harvested / All filters partition the list | T8.7-17, 18 | PASS |
| Application login cannot delete a harvest record | T8.7-19 | PASS |

## Not tested
- T8.7-20 The Harvests screen (clicking, zero-kilogram confirmation prompt, live yield preview): the screen's source file
  was not supplied. Stage 8.7 is therefore **not closed** until this screen is checked.
- The weighted-yield figure shown on the dashboard is checked against the rule in Stage 8.8.
