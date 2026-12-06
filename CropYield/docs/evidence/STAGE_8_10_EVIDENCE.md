# Stage 8.10 evidence - Validation, error handling, logging, transactions

Run: 2026-12-03 06:15, real database, `uv run python tests/verify_8_10.py`
Log: `logs/verify_8_10_20261203_061540.log`

**Result: 16 PASS (incl. one INFO), 0 FAIL, 0 SKIPPED.** Nothing committed.

| Area | Tests | Outcome |
|---|---|---|
| 21 failure kinds -> short plain message, no SQLSTATE/SQL/secret, retryable only for 40001 | 01 | PASS |
| No double translation; technical text only in the log | 02, 03 | PASS |
| NUL character, SQL-looking text, Unicode, 5,000-char name (refused with a safe message) | 04-06 | PASS |
| Blank names incl. tab/newline (bug found and fixed in this stage) | 07 | PASS |
| Atomic rollback with a real FK error; connection usable after; reconnect after drop | 08-10 | PASS |
| Every friendly constraint message names a real constraint | 11 | PASS |
| Rotating log configured, exists, password absent from 11 log files | 12-14 | PASS |
| No bare `except:` | 15 | INFO: one deliberate clean-up handler at export_service.py:76 |
| Warning dialog for rule breaches, generic dialog for bugs | 16 | PASS |

## Finding and fix
- Tab/newline-only names were saved (SQL `btrim` removes only spaces). Fixed with `clean_text()` in registry_repository.py.
- Run showed 17 constraints without a custom message (all `ck_*_not_blank`, etc.). Messages added in database/exceptions.py; re-run needed to confirm the count drops.

## Not tested
- Concurrent edits from two sessions (40001 path tested with a simulated error only).
