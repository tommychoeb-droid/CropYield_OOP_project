# Live demo script (about 4.5 minutes)

**Before you start:** PostgreSQL service running; `uv run python check_db.py` ends "All checks completed"; app open on the Dashboard; demo data loaded (banner visible);
a second window with the exported CSV open; `logs/cropyield.log` ready. Close other apps. Use full-screen window.

| # | Say | Do | Expect |
|---|---|---|---|
| 1 | "The chip shows the least-privilege login, not postgres." | Point at header chip | Connected \| crop_yield_db as cropyield_app |
| 2 | "Every figure is read live. Yield is tonnes over actual harvested area." | Dashboard | 3.62 t/ha = 81.81 t / 22.61 ha; 24 awaiting + 32 harvested = 56 plantings |
| 3 | "Duplicate protection." | Farmers > Add farmer > "Mariama Koroma" | "Possible duplicate ... Save anyway?" -> choose No |
| 4 | "A rule the database enforces." | Cycles > a planting with area above the plot area (or date outside the cycle) | Plain sentence; nothing saved |
| 5 | "Recording a harvest." | Harvests > pick a NOT HARVESTED planting > 1200 kg | Status HARVESTED, yield shown; dashboard count moves 24 -> 23 |
| 6 | "Zero is a result, not a gap." | Record another with 0 kg (confirm) | HARVESTED - ZERO PRODUCTION, yield 0 |
| 7 | "No deleting." | Deactivate the test farm; run Actual yield report | Production still listed (Option A) |
| 8 | "Reports and exports." | Reports > Harvest status > Status = NOT HARVESTED > Run > Export CSV | 24 rows; open in Excel: blanks for unknown |
| 9 | "Errors are for users; details are for me." | Show log file | Technical text in log, none on screen |

**After the demo** run "Deactivate" on anything you created, or re-run `remove_demo_data.sql` only if you want a clean state. Do not delete real records.

**If something fails:** (a) say what you expected, (b) show the matching passing test in `logs/verify_*.log`, (c) move on. Fallbacks: database down -> start `postgresql-x64-18`
and press Refresh; screen frozen -> restart `uv run python app.py`; no time -> show step 2, 5, 8 only. Keep screenshots of each step in `docs/evidence/screenshots/` as a last resort.
