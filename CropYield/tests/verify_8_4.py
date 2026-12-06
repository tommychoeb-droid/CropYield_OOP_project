"""Stage 8.4 verification: secure connection + repository layer.

Run:   uv run python tests/verify_8_4.py
Opt-in write test (rolls back, but consumes one farmer ID number):
       uv run python tests/verify_8_4.py --with-rollback-test

Default mode only READS. It never prints or stores the password.
Writes an evidence file to logs/verify_8_4_<timestamp>.log
"""
import ast
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import APP_ROLE, LOG_DIR, DbSettings   # noqa: E402
from database.connection import Database                     # noqa: E402
from database.exceptions import AppError                     # noqa: E402

lines: list = []
results: list = []


def out(text=""):
    print(text)
    lines.append(text)


def check(test_id, name, passed, detail=""):
    status = "PASS" if passed else "FAIL"
    results.append((test_id, status))
    out(f"[{status}] {test_id}  {name}" + (f"  -> {detail}" if detail else ""))


def info(test_id, name, detail):
    results.append((test_id, "INFO"))
    out(f"[INFO] {test_id}  {name}  -> {detail}")


def static_sql_scan():
    """T8.4-07: no SQL text is built with f-strings, + or % formatting in repositories/ or ui/."""
    bad = []
    for folder in ("repositories", "ui"):
        for path in (ROOT / folder).glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr in ("execute", "fetch_all", "fetch_one") and node.args):
                    if isinstance(node.args[0], (ast.JoinedStr, ast.BinOp)):
                        bad.append(f"{path.name}:{node.lineno}")
    return bad


def finish():
    fails = [t for t, s in results if s == "FAIL"]
    passed = sum(1 for _, s in results if s == "PASS")
    out("")
    out(f"RESULT: {passed} passed, {len(fails)} failed" + (f"  (failed: {', '.join(fails)})" if fails else ""))
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / f"verify_8_4_{datetime.now():%Y%m%d_%H%M%S}.log"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Evidence saved: {path}")
    return 1 if fails else 0


def main():
    with_rollback = "--with-rollback-test" in sys.argv
    s = DbSettings.from_env()
    out(f"CropYield Stage 8.4 verification  {datetime.now():%Y-%m-%d %H:%M:%S}")
    out(f"Target: {s.user}@{s.host}:{s.port}/{s.dbname} schema={s.schema}")
    out("")

    # ---- secrets handling (no database needed)
    check("T8.4-01a", "password hidden from repr()", not s.password or s.password not in repr(s))
    gitignore = (ROOT / ".gitignore").read_text()
    check("T8.4-01b", ".env is git-ignored", any(x.strip() == ".env" for x in gitignore.splitlines()))
    example = (ROOT / ".env.example").read_text()
    check("T8.4-01c", ".env.example holds no password",
          [x for x in example.splitlines() if x.startswith("PGPASSWORD")] == ["PGPASSWORD="])
    check("T8.4-01d", ".env.example uses the app login, not postgres", f"PGUSER={APP_ROLE}" in example)
    check("T8.4-01e", "application is configured to use the least-privilege login",
          s.user == APP_ROLE, f"PGUSER is {s.user}")

    bad = static_sql_scan()
    check("T8.4-07", "all repository/UI SQL uses %s parameters (no f-string/concat SQL)",
          not bad, "none found" if not bad else ", ".join(bad))

    # ---- database checks
    db = Database(s)
    try:
        db.connect()
    except AppError as exc:
        check("T8.4-02", "connect with .env settings", False, exc.user_message)
        return finish()
    check("T8.4-02", "connect with .env settings", True)

    try:
        me = db.fetch_one(
            "SELECT current_user AS u, current_schemas(false) AS schemas, version() AS ver, "
            "(SELECT rolsuper FROM pg_roles WHERE rolname = current_user) AS is_super, "
            "(SELECT rolcreatedb OR rolcreaterole FROM pg_roles WHERE rolname = current_user) AS is_admin")
        out(f"       server: {me['ver'].split(',')[0]}")
        check("T8.4-03a", "search_path starts with the cropyield schema",
              me["schemas"][:1] == [s.schema], str(me["schemas"]))
        check("T8.4-03b", "login is not a superuser", not me["is_super"])
        check("T8.4-03c", "login cannot create databases or roles", not me["is_admin"])

        # ---- privilege matrix from the live catalogue
        out("")
        out("Privilege matrix (live, via has_table_privilege):")
        out(f"  {'object':<30}{'kind':<7} SEL INS UPD DEL")
        rows = db.fetch_all(
            """SELECT c.relname AS obj, c.relkind AS kind,
                      has_table_privilege(current_user, c.oid, 'SELECT') AS can_s,
                      has_table_privilege(current_user, c.oid, 'INSERT') AS can_i,
                      has_table_privilege(current_user, c.oid, 'UPDATE') AS can_u,
                      has_table_privilege(current_user, c.oid, 'DELETE') AS can_d
               FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
               WHERE n.nspname = %s AND c.relkind IN ('r', 'v')
               ORDER BY c.relkind DESC, c.relname""", (s.schema,))
        yn = lambda b: "yes" if b else "no "
        any_delete, bad_view_write, bad_base = [], [], []
        for r in rows:
            out(f"  {r['obj']:<30}{'view' if r['kind'] == 'v' else 'table':<7} "
                f"{yn(r['can_s'])} {yn(r['can_i'])} {yn(r['can_u'])} {yn(r['can_d'])}")
            if r["can_d"]:
                any_delete.append(r["obj"])
            if r["kind"] == "v" and (r["can_i"] or r["can_u"]):
                bad_view_write.append(r["obj"])
            if (r["kind"] == "r" and r["obj"] != "legacy_record_crosswalk"
                    and not (r["can_s"] and r["can_i"] and r["can_u"])):
                bad_base.append(r["obj"])
        out("")
        check("T8.4-04a", "app login has NO delete right on any table or view",
              not any_delete, "none" if not any_delete else ", ".join(any_delete))
        check("T8.4-04b", "reporting views are read-only for the app",
              not bad_view_write, "ok" if not bad_view_write else ", ".join(bad_view_write))
        check("T8.4-04c", "app can read, add and edit every working table",
              not bad_base, "ok" if not bad_base else ", ".join(bad_base))

        proc = db.fetch_one("SELECT has_function_privilege(current_user, "
                            "'cropyield.sp_record_harvest(bigint,date,numeric,numeric,text)', 'EXECUTE') AS ok")
        check("T8.4-05a", "app can EXECUTE sp_record_harvest", proc["ok"])
        ddl = db.fetch_one("SELECT has_schema_privilege(current_user, %s, 'CREATE') AS c1, "
                           "has_schema_privilege(current_user, 'public', 'CREATE') AS c2", (s.schema,))
        check("T8.4-05b", "app cannot create objects (no DDL rights)", not ddl["c1"] and not ddl["c2"],
              f"cropyield CREATE={ddl['c1']}, public CREATE={ddl['c2']}")

        # ---- reads work through the views (constant view names, never user input)
        counts = {v: db.fetch_one(f"SELECT count(*) AS n FROM {v}")["n"]
                  for v in ("v_crop_planting_status", "v_actual_yield_by_planting", "v_production_cycle_summary")}
        check("T8.4-06", "three reporting views readable", True, str(counts))

        # ---- reconnection
        db._conn.close()                       # simulate a dropped link
        was_dead = not db.is_alive()
        db.ensure_connected()
        check("T8.4-08", "dropped connection is detected and reopened automatically",
              was_dead and db.is_alive())

        # ---- user-safe error messages
        missing = Database(DbSettings(s.host, s.port, "cropyield_does_not_exist", s.user, s.password, s.schema))
        try:
            missing.connect()
            check("T8.4-09a", "missing database gives a safe message", False, "connected unexpectedly")
        except AppError as exc:
            check("T8.4-09a", "missing database gives a safe message",
                  "not found" in exc.user_message.lower() and (not s.password or s.password not in exc.user_message),
                  exc.user_message)
        down = Database(DbSettings(s.host, 59999, s.dbname, s.user, s.password, s.schema))
        try:
            down.connect()
            check("T8.4-09b", "unreachable server gives a safe message", False, "connected unexpectedly")
        except AppError as exc:
            check("T8.4-09b", "unreachable server gives a safe message",
                  "cannot reach" in exc.user_message.lower() and (not s.password or s.password not in exc.user_message),
                  exc.user_message)

        nologin = Database(DbSettings(s.host, s.port, s.dbname, "cropyield_no_such_login", "wrong-test-password", s.schema))
        try:
            nologin.connect()
            check("T8.4-09c", "rejected login gives a safe message", False, "connected unexpectedly")
        except AppError as exc:
            check("T8.4-09c", "rejected login gives a safe message",
                  "login failed" in exc.user_message.lower() and "wrong-test-password" not in exc.user_message,
                  exc.user_message)

        # ---- opt-in rollback test
        if with_rollback:
            before = db.fetch_one("SELECT count(*) AS n FROM farmers")["n"]
            try:
                with db.transaction() as cur:
                    cur.execute("INSERT INTO farmers (farmer_name) VALUES (%s)", ("ROLLBACK TEST - must not persist",))
                    raise RuntimeError("forced failure inside the transaction")
            except AppError:
                pass
            after = db.fetch_one("SELECT count(*) AS n FROM farmers")["n"]
            check("T8.4-10", "failed transaction is rolled back (atomicity)",
                  before == after, f"{before} -> {after} farmers")
        else:
            info("T8.4-10", "rollback test", "skipped (run with --with-rollback-test)")

        # ---- password not in the log file
        logf = LOG_DIR / "cropyield.log"
        if s.password and logf.exists():
            check("T8.4-11", "password does not appear in logs/cropyield.log",
                  s.password not in logf.read_text(encoding="utf-8", errors="ignore"))
        else:
            info("T8.4-11", "log scan", "skipped (no log file yet or empty password)")
    except AppError as exc:
        check("T8.4-ERR", "unexpected database error", False, exc.user_message)
    finally:
        db.close()
    return finish()


if __name__ == "__main__":
    sys.exit(main())
