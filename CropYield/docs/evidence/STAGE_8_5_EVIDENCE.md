# Stage 8.5 evidence - farmer, farm and plot management

Recorded 2026-12-02. Only executed tests are marked PASS. Anything not executed is marked SKIPPED or NOT TESTED.

## Environment
- Real machine: Windows, `C:\Projects\CropYield`, PostgreSQL 18.6, database `crop_yield_db`, schema `cropyield`.
- Login used by the test: `cropyield_app` (least-privilege login from Stage 8.4).
- Command: `uv run python tests/verify_8_5.py --admin-user postgres`
- Real-database logs: `logs\verify_8_5_20261201_234602.log` and `logs\verify_8_5_20261202_082908.log`
  (two runs, identical result).

## Result on the real database
**38 passed, 0 failed, 1 skipped.** All test rows were rolled back; the database was left unchanged.

| Area | Tests | Status |
|---|---|---|
| Connection | T8.5-00 | PASS |
| Farmer add, rename, search, wildcard text, blank name | T8.5-01a to 01e | PASS |
| Duplicate warnings (farmer, farm per farmer, plot per farm) | T8.5-02a to 02d | PASS |
| Farm add, edit, change farmer, search | T8.5-03a to 03c | PASS |
| Plot add, unknown area stored as NULL, zero/negative area rejected, edit, search | T8.5-04a to 04e | PASS |
| Farmer -> farm -> plot counts and pick-lists | T8.5-05a to 05c | PASS |
| Active / inactive behaviour (no cascade, history kept) | T8.5-06a to 06d | PASS |
| Plot-reactivation guard | T8.5-07a to 07c | PASS |
| Foreign-key wording: missing parent (farmer, farm, district), message logic, app cannot delete | T8.5-08a to 08d | PASS |
| Restricted-delete wording with an administrator login | T8.5-08e, 08f | **SKIPPED** (admin login was rejected twice, so these were not executed) |
| Pages load, Show inactive, confirm/cancel prompts, reactivation guard through the page, form validation | T8.5-09a to 09f | PASS |

## Manual evidence (real window)
Screenshot of the Plots page: reactivating Plot B (ID 8) of "Kamakwie Valley Farm (Demo)" while that farm
was inactive showed the dialog *"This plot belongs to the inactive farm ... Reactivate the farm first, then
reactivate the plot."* Screenshot of the Farmers page with "Show inactive" ticked: inactive farmers greyed out
with an Inactive badge.

## Defect fixed in this stage
`23503` (foreign-key violation) was always shown as "linked to other records and cannot be removed".
A missing parent (insert/update) and a restricted delete are now different messages. Fix: `database/exceptions.py`.
With the old wording restored, tests T8.5-08a, 08b and 08c fail; with the fix they pass.

Other changes: `set_plot_active` refuses to reactivate a plot whose farm is inactive; a named CHECK constraint that
is not in the message map no longer shows raw PostgreSQL text.

## Known behaviour and open points (not hidden)
- Deactivating a farmer or farm does not deactivate the farms or plots below it (the confirm prompt says so).
- Reactivating a farm while its farmer is inactive is NOT blocked (only the plot-under-farm rule was requested).
- Blank farmer name: the real database rejects it with the generic message "The values entered break a data rule."
  A specific sentence could be added once the constraint name is known.
- Not tested: clicking Save/Cancel in the add/edit dialogs (validation and saving were tested directly).
- Not tested: restricted-delete wording against the real database (T8.5-08e/08f); the same message logic is
  covered by T8.5-08c and was proven on a development copy.
