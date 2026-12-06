-- =====================================================================================
-- Stage 8.4: least-privilege hardening for the application login (cropyield_app)
-- Run in pgAdmin Query Tool as your ADMIN login (postgres), connected to crop_yield_db.
-- Safe to re-run. Changes permissions only; no data and no table design is touched.
--
-- Why: the database dump showed cropyield_app holding DELETE on every table and
-- INSERT/UPDATE/DELETE on the three reporting views, and default privileges that would
-- hand DELETE to every future table. The design says the app reads, adds and edits,
-- and deactivates (is_active) instead of deleting.
-- =====================================================================================
BEGIN;

-- 1. Start from nothing on every existing table and view, then give back only what the app needs.
REVOKE ALL ON ALL TABLES IN SCHEMA cropyield FROM cropyield_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA cropyield TO cropyield_app;

-- 2. Reporting views are read-only for the app.
REVOKE INSERT, UPDATE ON
    cropyield.v_actual_yield_by_planting,
    cropyield.v_crop_planting_status,
    cropyield.v_production_cycle_summary
FROM cropyield_app;

-- 3. Migration-only table: the app may read it but never write it.
REVOKE INSERT, UPDATE ON cropyield.legacy_record_crosswalk FROM cropyield_app;

-- 4. Future tables created by postgres must not hand DELETE to the app login.
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA cropyield
    REVOKE DELETE ON TABLES FROM cropyield_app;

-- 5. The app can call the harvest procedure and the yield function, and nothing else is changed.
GRANT EXECUTE ON ALL ROUTINES IN SCHEMA cropyield TO cropyield_app;

COMMIT;

-- Evidence query (read-only). Expected: can_delete is false everywhere; the views and
-- legacy_record_crosswalk show can_insert/can_update false.
SELECT c.relname AS object,
       CASE c.relkind WHEN 'r' THEN 'table' WHEN 'v' THEN 'view' END AS kind,
       has_table_privilege('cropyield_app', c.oid, 'SELECT') AS can_select,
       has_table_privilege('cropyield_app', c.oid, 'INSERT') AS can_insert,
       has_table_privilege('cropyield_app', c.oid, 'UPDATE') AS can_update,
       has_table_privilege('cropyield_app', c.oid, 'DELETE') AS can_delete
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'cropyield' AND c.relkind IN ('r', 'v')
ORDER BY kind, object;
