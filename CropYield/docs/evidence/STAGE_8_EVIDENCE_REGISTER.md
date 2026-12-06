# Stage 8 evidence register (8.1 - 8.11)

Rule: PASS only if executed on the real database or real app. Anything else is SKIPPED, BLOCKED or labelled local.

| Milestone | Scope | Status | Evidence |
|---|---|---|---|
| 8.1 Architecture | layers: database / repositories / services / ui | **EVIDENCE TO WRITE** (describe from the files; no test) | folder tree, `docs/` |
| 8.2 Environment | uv, venv, dependencies, .env | **EVIDENCE TO WRITE** | `uv sync` output, `pyproject.toml` |
| 8.3 UI foundation | theme, tables, forms, main window | **SCREENSHOTS NEEDED** (QA-M-01) | screenshots |
| 8.4 Least privilege | no DELETE for app login | PASS (earlier run, verify_8_4 log) | STAGE_8_4 log |
| 8.5 Registry | farmers, farms, plots | PASS 38 / SKIPPED 1 (08e admin login) | STAGE_8_5_EVIDENCE.md |
| 8.6 Cycles/plantings | | PASS 27 / SKIPPED 1 (UI) | STAGE_8_6_EVIDENCE.md |
| 8.7 Harvests | | PASS 20 / SKIPPED 1 (UI) | STAGE_8_7_EVIDENCE.md |
| 8.8 Dashboard | | PASS 13 / SKIPPED 1 (UI) | STAGE_8_8_EVIDENCE.md |
| 8.9 Reports and exports | | PASS 29 | STAGE_8_9_EVIDENCE.md |
| 8.10 Errors/logging/transactions | | PASS 16 | STAGE_8_10_EVIDENCE.md |
| Crops reference | | local 12/12; **real run pending** | verify_crops.py |
| 8.11 Walkthrough | 20 manual checks | **PENDING (you)** | QA_TEST_REGISTER.csv, screenshots |

Known limitations to state honestly in the report: the T8.5-08e admin check was skipped; the three UI checks (T8.6-18, T8.7-20, T8.8-13)
are covered by the manual walkthrough instead of scripts; reactivating a farm under an inactive farmer is allowed by design.
