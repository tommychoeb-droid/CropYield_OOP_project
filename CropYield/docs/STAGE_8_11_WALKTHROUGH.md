# Stage 8.11 - End-to-end walkthrough (about 40 minutes, on your own machine)

Rules: do every step with the real app, take a screenshot named exactly as shown (save in `docs/evidence/screenshots/`), then fill the
**Actual result** and **Status** (PASS / FAIL) columns of `docs/qa/QA_TEST_REGISTER.csv` for rows QA-M-01 to QA-M-20.
If a step fails, do not fix it silently: write FAIL, describe what you saw, and send it to me. A FAIL with a fix and retest is stronger
evidence than a PASS.

Use a test farmer named `QA Test Farmer` so the data is easy to tell apart (deactivate it afterwards; nothing is deleted).

| Row | What to do | Screenshot |
|---|---|---|
| QA-M-01 | `uv run python app.py` | QA-M-01.png (whole window) |
| QA-M-02..04 | Farmers: add, duplicate, blank | QA-M-02.png, 03.png, 04.png |
| QA-M-05..06 | Farm, plot, reactivation guard | QA-M-05.png, 06.png |
| QA-M-07 | Crops: add crop + variety + duplicate | QA-M-07.png |
| QA-M-08..09 | Cycle and planting rules | QA-M-08.png, 09.png |
| QA-M-10..13 | Harvest, zero, duplicate, rules | QA-M-10.png ... 13.png |
| QA-M-14 | Dashboard | QA-M-14.png |
| QA-M-15..17 | Reports and exports (keep the CSV and JSON files) | QA-M-15.png, 16.png (Excel), 17.png |
| QA-M-18 | Deactivate keeps history | QA-M-18.png |
| QA-M-19..20 | Stop PostgreSQL, observe message; check the log | QA-M-19.png, 20.png |

Full step text, expected result and setup are in the register. Windows tip: stop/start PostgreSQL in `services.msc`
(service name starts with `postgresql-x64-18`), run as administrator.
