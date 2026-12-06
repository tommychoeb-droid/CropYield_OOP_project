# CropYield (Stage 8 - design pass, cycles, plantings and harvests)

Run:        uv run python app.py
Check DB:   uv run python check_db.py
Smoke test: uv run python tests/smoke_ui.py      (read-only)
Verify 8.4: uv run python tests/verify_8_4.py     (read-only; add --with-rollback-test for the atomicity check)
Verify 8.5: uv run python tests/verify_8_5.py     (writes inside one transaction that is rolled back; keeps nothing)
            add --admin-user postgres to also prove the 'restricted delete' message (asks for the admin password, hidden)

Demo data (optional, run in pgAdmin as your ADMIN login):
  database/sql/demo_data.sql          adds clearly marked "(Demo)" farms with cycles, plantings and harvests
  database/sql/remove_demo_data.sql   removes only those demo records

Security (run once in pgAdmin as ADMIN): database/sql/harden_app_privileges.sql
  removes DELETE and view-write rights from the app login (cropyield_app).

Never commit .env.
