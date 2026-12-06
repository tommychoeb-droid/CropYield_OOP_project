# Stage 8.8 evidence - dashboard figures from the reporting views

Recorded 2026-12-02. Only executed tests are marked PASS.

## Environment
Real machine: Windows, `C:\Projects\CropYield`, PostgreSQL 18.6, `crop_yield_db`, schema `cropyield`, login `cropyield_app`.
Command: `uv run python tests/verify_8_8.py`   Log: `logs\verify_8_8_20261202_084619.log`

## Result on the real database
**13 passed, 0 failed, 1 skipped.** All test rows were rolled back; the database was left unchanged.

Live figures at the time of the run: 13 active farmers, 13 farms, 17 plots, 36 cycles, 56 plantings
(24 awaiting harvest, 31 harvested, 1 zero-production), 81,811.45 kg harvested over 22.605 ha.
These agree with the totals confirmed earlier (56 plantings, 32 harvests = 31 + 1, 36 cycles).

| Check | Test | Status |
|---|---|---|
| All 11 headline figures equal an independent calculation from the base tables (not the views) | T8.8-01 | PASS |
| Awaiting 24 + harvested 31 + zero-production 1 = 56 plantings (none lost or double counted) | T8.8-02 | PASS |
| Hero yield 3.6192 t/ha = total tonnes / total ACTUAL area; the simple average of yields (3.8276) is a different number and is not used | T8.8-03 | PASS |
| Charts by crop (5 groups), district (5) and season (4) equal independent queries and each adds up to the headline total | T8.8-04 | PASS |
| Recent-harvests list shows 6 rows, newest first | T8.8-05 | PASS |
| Demonstration-data banner flag matches the "(Demo)" farm names | T8.8-06 | PASS |
| Adding 3 known harvests (8000, 2500, 0 kg on 2 + 5 + 1 ha) and 1 pending planting moved counts, kilograms (+10,500) and area (+8 ha) by exactly the expected amounts | T8.8-07 | PASS |
| Weighted yield moved to exactly (all kg / 1000) / (all actual area): 3.0162 | T8.8-08 | PASS |
| Zero-production and awaiting plantings are counted in their own groups | T8.8-09 | PASS |
| Charts gained exactly 10.5 tonnes; new season appeared | T8.8-10 | PASS |
| Newest harvests head the recent list with their status | T8.8-11 | PASS |
| Option A: deactivating the plot, farm and farmer lowers the active counts by 1 each; production, area, plantings and charts are unchanged | T8.8-12 | PASS |

## Not tested
- T8.8-13 The dashboard screen itself (cards, six charts, amber demonstration banner, layout on the real monitor):
  its source file was not supplied. Stage 8.8 is therefore **not closed** until the screen is checked.
- The view `v_production_cycle_summary` is not used by the dashboard query; it is covered by the Stage 8.9 reports.
