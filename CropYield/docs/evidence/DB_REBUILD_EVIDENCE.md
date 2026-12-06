# Evidence: the repository can rebuild the database

Date: 2026-12-06, PostgreSQL 18.6, Windows, run by the author.

1. `pg_dump -U postgres -d crop_yield_db -n cropyield --schema-only --no-owner -f database\sql\01_schema.sql` -> file created, 41,104 bytes.
2. Empty scratch database `crop_yield_test` created; `psql -f database\sql\01_schema.sql` ran to the end with **no ERROR lines**:
   1 schema, 5 functions, 1 procedure, 11 tables, 3 views, 7 indexes, 4 triggers, 31 grants, default privileges.
3. `SELECT count(*) FROM information_schema.tables WHERE table_schema='cropyield' AND table_type='BASE TABLE'` -> **11**, equal to `check_db.py` on the real database.
4. Scratch database dropped.

Not covered: the reference data (districts, crops, varieties, seasons) is not in `01_schema.sql`; `02_reference_data.sql` is still to be exported.
The test checked table count only; it did not re-run `verify_*` scripts against the rebuilt copy.
