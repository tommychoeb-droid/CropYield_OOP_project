# Stage 8.6 evidence - production cycles and crop planting

Recorded 2026-12-02. Only executed tests are marked PASS.

## Environment
Real machine: Windows, `C:\Projects\CropYield`, PostgreSQL 18.6, `crop_yield_db`, schema `cropyield`, login `cropyield_app`.
Command: `uv run python tests/verify_8_6.py`

## Real-database runs
| Run | Result | Log |
|---|---|---|
| 08:34 | 23 passed, **1 failed (T8.6-16)**, 1 skipped | `logs\verify_8_6_20261202_083454.log` |
| 08:37 (after fix) | 25 passed, 0 failed, 1 skipped | `logs\verify_8_6_20261202_083735.log` |
| 08:42 (two date tests added) | **27 passed, 0 failed, 1 skipped** | `logs\verify_8_6_20261202_084223.log` |

All test rows were rolled back; the database was left unchanged.

## Defect found and fixed
T8.6-16: a planting for a missing production cycle showed the vague text "This change conflicts with a related
record". The database's planting trigger raises a foreign-key error with its own sentence, which the translator
did not use. Fix in `database/exceptions.py`: an error raised by a trigger (no constraint name) now shows the
trigger's own sentence; ordinary foreign-key errors keep the 8.5 wording. Re-run: PASS.

## Executed on the real database (25 PASS)
Seasons: create, duplicate name+year refused, same name in another year allowed (T8.6-01a to 01c).
Cycles: create and list with farmer/farm/plot/season/dates/rainfall; open cycle (NULL end and rainfall);
several cycles on one plot in one season; end before start refused, same-day end accepted; negative rainfall
refused, zero rainfall kept distinct from unknown; edit and invalid edit; missing plot/season wording;
plot pick-list only offers active plots of active farms; search incl. wildcard text (T8.6-02a to 08).
Plantings: create (starts NOT HARVESTED, no yield, blank notes NULL); intercropping with overlapping areas
(3 plantings, 2 crops, 10 ha on a 5 ha plot, accepted); area of zero/negative refused; area above the plot area
refused ("Planted area (5.001) cannot exceed the known plot area (5.000 hectares)"), equal accepted; unknown plot
area accepts any area; app lists for water management and production system match the database rules (6 of 6
combinations accepted, an unlisted value refused); edit and invalid edit; plot cannot shrink below an existing
planting ("Plot area cannot be reduced below an existing individual crop planting area."); variety list follows
the crop; cycle counts; missing cycle/variety refused clearly; planting before the cycle start refused
("Planting date cannot be before the production-cycle start date.") (T8.6-09a to 17).

## Date-window tests (added later, executed on the real database at 08:42 - PASS)
- T8.6-19 planting after the cycle end refused ("Planting date cannot be after the production-cycle end date."); a planting ON the end date is accepted (dates are inclusive).
- T8.6-20 cycle dates cannot be edited to exclude existing plantings ("Cycle dates would exclude an existing planting or harvest. Review the cycle and its records."); saved dates unchanged.

## Not tested
- T8.6-18 The Cycles and plantings screen (dialogs, tables, clicking): the screen's source file was not supplied.
  Stage 8.6 is therefore **not closed** until this screen is checked.
