# Stage 8.9 evidence - Reports and exports

## Automated run on the real database (2026-12-04 07:26, `cropyield_app`)
`uv run python tests/verify_8_9.py` -> **29 PASS, 0 FAIL, 0 SKIPPED**. Log: `logs/verify_8_9_20261204_072658.log`.
(Earlier backend-only run 2026-12-03: 28 PASS, 1 SKIPPED.)

| Area | Tests | Outcome |
|---|---|---|
| Row counts vs independent queries (64 plantings, 38 harvests, 38 cycles) | 01 | PASS |
| Filters: status, crop, district, season, dates, farmer, farm, text, combined | 02-08, 23 | PASS |
| Empty result; invalid or unavailable filters refused | 09, 10 | PASS |
| Option A: inactive records stay in reports | 11 | PASS |
| Weighted yield by crop/district/season/farmer/farm; totals reconcile | 12, 13, 24 | PASS |
| Highest-yielding crops, pending harvests (26), expected vs actual | 25-27 | PASS |
| CSV/JSON: NOT HARVESTED (empty/null) vs ZERO (0), BOM, formula guard, metadata | 14-18 | PASS |
| No overwrite, atomic write, read-only | 19-21 | PASS |
| Reports screen (offscreen: filters, preview, CSV/JSON export, cancelled dialog, sidebar) | 22 | PASS |
| Every filter on all 11 reports (108 runs) | 28 | PASS |

## Manual evidence on the user's machine (2026-12-04)
- Reports screen opened from the sidebar, report "Harvest status by planting" run: 56 rows (the status/date filters were off, so this is every planting shown).
- CSV export `harvest_status_20261204_072753.csv`: header = column labels; blank yield and production for NOT HARVESTED rows; `0.00` / `0.0000` for the zero-production planting (HARVESTED - ZERO PRODUCTION).
- Layout defects found on first view (overlapping labels, squeezed table, clipped filter boxes at high display scaling) were fixed in two updates; the final screenshot shows the page scrolling with a readable table.

## Not tested
- Windows save dialog beyond the default export folder; JSON export by hand; the other 10 reports opened by hand.
