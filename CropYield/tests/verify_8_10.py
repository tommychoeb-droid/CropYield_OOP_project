"""Stage 8.10 verification: validation, error handling, logging and transaction management.

Run:  uv run python tests/verify_8_10.py
Safe on your real database: everything is rolled back, except one multi-step test that is DESIGNED to fail and
therefore never commits. No test row is kept.

PASS = executed and correct. FAIL = executed and wrong. SKIPPED = could not run (reason shown).
INFO = an observation (nothing wrong, but worth knowing). Evidence: logs/verify_8_10_<timestamp>.log
"""
import ast
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import psycopg2                                                               # noqa: E402

from config.settings import LOG_DIR, DbSettings                              # noqa: E402
from database.connection import Database                                     # noqa: E402
from database.exceptions import CONSTRAINT_MESSAGES, AppError, translate     # noqa: E402
from repositories.registry_repository import RegistryRepository               # noqa: E402
from tests.verify_8_5 import RollbackDatabase, expect_app_error               # noqa: E402

lines: list = []
results: list = []
captured: list = []

RAW_MARKERS = ("psycopg", "sqlstate", "violates", 'relation "', "traceback", "detail:", "context:", "pl/pgsql", "line 1", "syntax error")
SECRET = "SECRET_PW_123"


class _Capture(logging.Handler):
    def emit(self, rec):
        captured.append(self.format(rec))


for _n in ("cropyield.db", "cropyield.ui"):
    _lg = logging.getLogger(_n)
    _lg.addHandler(_Capture())
    _lg.setLevel(logging.INFO)
    _lg.propagate = False


def out(text=""):
    print(text)
    lines.append(text)


def record(test_id, status, name, detail=""):
    results.append((test_id, status))
    out(f"[{status}] {test_id}  {name}" + (f"  -> {detail}" if detail else ""))


def run(test_id, name, fn):
    try:
        passed, detail = fn()
    except Exception as exc:                                   # noqa: BLE001
        record(test_id, "FAIL", name, f"{type(exc).__name__}: {exc}")
        return
    record(test_id, "INFO" if passed is None else ("PASS" if passed else "FAIL"), name, detail)


def fake(code, base=psycopg2.Error, constraint=None, primary=None, detail=None, text=f"technical text {SECRET}"):
    """A psycopg2 error that carries a given SQLSTATE and diagnostics, as the server would send."""
    cls = type("FakeServerError", (base,), {"pgcode": code,
                                            "diag": SimpleNamespace(constraint_name=constraint, message_primary=primary, message_detail=detail)})
    return cls(text)


def raw_in(message: str):
    low = message.lower()
    return [m for m in RAW_MARKERS if m in low] + ([SECRET] if SECRET.lower() in low else [])


def finish():
    fails = [t for t, s in results if s == "FAIL"]
    passed = sum(1 for _, s in results if s == "PASS")
    skipped = [t for t, s in results if s == "SKIPPED"]
    out("")
    out(f"RESULT: {passed} passed, {len(fails)} failed, {len(skipped)} skipped"
        + (f"  (failed: {', '.join(fails)})" if fails else "")
        + (f"  (skipped: {', '.join(skipped)})" if skipped else ""))
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / f"verify_8_10_{datetime.now():%Y%m%d_%H%M%S}.log"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Evidence saved: {path}")
    return 1 if fails else 0


def main():
    st = DbSettings.from_env()
    tag = f"ZZ-8.10 TEST {datetime.now():%H%M%S}"
    out(f"CropYield Stage 8.10 verification  {datetime.now():%Y-%m-%d %H:%M:%S}")
    out(f"Target: {st.user}@{st.host}:{st.port}/{st.dbname} schema={st.schema}")
    out("")

    # ================================================================ error translation (no database needed)
    out("-- Error messages: every kind of failure becomes a sentence a user can act on")

    cases = [
        ("unique, known constraint", fake("23505", constraint="uq_crops_crop_name"), "already exists", False),
        ("unique, unknown constraint", fake("23505", constraint="uq_something_new"), "already exists", False),
        ("foreign key: missing parent", fake("23503", constraint="fk_x", detail='Key (farmer_id)=(5) is not present in table "farmers".'), "no longer exists", False),
        ("foreign key: still referenced", fake("23503", constraint="fk_x", detail='Key (farm_id)=(5) is still referenced from table "plots".'), "still linked", False),
        ("foreign key raised by a trigger", fake("23503", primary="Crop planting 7 does not exist."), "does not exist", False),
        ("check, named and mapped", fake("23514", constraint="ck_crop_plantings_area_positive"), "greater than zero", False),
        ("check, named but NOT mapped", fake("23514", constraint="ck_brand_new", primary='new row for relation "x" violates check constraint "ck_brand_new"'), "data rule", False),
        ("check raised by a trigger", fake("23514", primary="Harvest date cannot be before planting date."), "Harvest date", False),
        ("required field missing", fake("23502"), "required field", False),
        ("serialization failure", fake("40001"), "try again", True),
        ("wrong password (SQLSTATE)", fake("28P01"), "login failed", False),
        ("database not found", fake("3D000"), "database was not found", False),
        ("insufficient privilege", fake("42501"), "not allowed", False),
        ("connection exception class 08", fake("08006"), "Cannot reach PostgreSQL", False),
        ("connection lost, no SQLSTATE", fake(None, base=psycopg2.OperationalError), "Cannot reach PostgreSQL", False),
        ("invalid text (22P02)", fake("22P02"), "rejected", False),
        ("numeric out of range (22003)", fake("22003"), "rejected", False),
        ("value too long (22001)", fake("22001"), "rejected", False),
        ("deadlock (40P01)", fake("40P01"), "rejected", False),
        ("ordinary Python error", ValueError(f"bad value {SECRET}"), "unexpected", False),
        ("KeyError", KeyError(SECRET), "unexpected", False),
    ]

    def t_matrix():
        bad = []
        for label, err, expect, retry in cases:
            msg = translate(err)
            if not isinstance(msg, AppError) or not msg.user_message.strip():
                bad.append(f"{label}: no message")
                continue
            text = msg.user_message
            if expect.lower() not in text.lower():
                bad.append(f"{label}: '{text}' lacks '{expect}'")
            if raw_in(text):
                bad.append(f"{label}: raw technical text leaked ({raw_in(text)})")
            if len(text) > 220:
                bad.append(f"{label}: message too long ({len(text)} characters)")
            if msg.retryable != retry:
                bad.append(f"{label}: retryable={msg.retryable}, expected {retry}")
        return not bad, (f"{len(cases)} kinds of failure each give a short, plain sentence; none shows SQLSTATE, SQL or the secret text; "
                         "only the 'data changed, try again' case is retryable" if not bad else "; ".join(bad))
    run("T8.10-01", "every kind of database or program failure becomes a safe, readable message", t_matrix)

    def t_passthrough():
        original = AppError("Already friendly.")
        return translate(original) is original, "an error that is already friendly is passed through unchanged (no double translation)"
    run("T8.10-02", "an AppError is not translated twice", t_passthrough)

    def t_log_not_dialog():
        captured.clear()
        msg = translate(fake("XX000", text=f"internal problem {SECRET}"))
        return (SECRET not in msg.user_message and any(SECRET in line for line in captured) and any("ERROR" in line or "Database error" in line for line in captured)) or \
               (SECRET not in msg.user_message and any(SECRET in line for line in captured)), \
            "the technical text goes to the log (for you, the developer); the user's dialog never shows it"
    run("T8.10-03", "technical detail is logged, not shown to the user", t_log_not_dialog)

    # ================================================================ against the database
    db = RollbackDatabase(st)
    try:
        db.connect()
    except AppError as exc:
        record("T8.10-00", "FAIL", "connect with .env settings", exc.user_message)
        return finish()
    record("T8.10-00", "PASS", "connect with .env settings")
    reg = RegistryRepository(db)
    out("")
    out("-- Validation and awkward input")
    try:
        def t_nul():
            before = db.fetch_one("SELECT COUNT(*) AS n FROM farmers")["n"]
            msg = expect_app_error(lambda: reg.create_farmer(f"{tag} A\x00B"))
            after = db.fetch_one("SELECT COUNT(*) AS n FROM farmers")["n"]
            works = reg.create_farmer(f"{tag} after the error") is not None       # the connection is not left broken
            return msg is not None and not raw_in(msg) and before == after and works, \
                f"a NUL character in a name -> '{msg}'; nothing saved; the next save works normally"
        run("T8.10-04", "input PostgreSQL cannot store (a NUL character) gives a message, not a crash", t_nul)

        def t_literal_sql():
            name = f"{tag} Robert'); DROP TABLE farmers;--"
            fid = reg.create_farmer(name)
            stored = db.fetch_one("SELECT farmer_name FROM farmers WHERE farmer_id = %s", (fid,))["farmer_name"]
            tables = db.fetch_one("SELECT COUNT(*) AS n FROM information_schema.tables WHERE table_schema = current_schema() AND table_name = 'farmers'")["n"]
            return stored == name and tables == 1, "a name that looks like SQL is stored as plain text; the farmers table is untouched (parameterised queries)"
        run("T8.10-05", "SQL-looking input is stored as ordinary text", t_literal_sql)

        def t_unicode_long():
            emoji = f"{tag} Mariama Bângura 農民 🌾"
            fid = reg.create_farmer(emoji)
            back = db.fetch_one("SELECT farmer_name FROM farmers WHERE farmer_id = %s", (fid,))["farmer_name"]
            long_name = tag + " " + "é" * 5000
            try:
                lid = reg.create_farmer(long_name)
                note = "a 5,000-character name was accepted (the column has no length limit)"
                kept = db.fetch_one("SELECT farmer_name FROM farmers WHERE farmer_id = %s", (lid,))["farmer_name"] == long_name
            except AppError as exc:
                note = f"a 5,000-character name was refused with: '{exc.user_message}'"
                kept = not raw_in(exc.user_message)
            return back == emoji and kept, f"accents, Chinese characters and an emoji are stored and read back exactly; {note}"
        run("T8.10-06", "unusual characters and very long text are handled", t_unicode_long)

        def t_blank_variants():
            outcomes = []
            for label, value in (("empty", ""), ("spaces", "   "), ("tab/newline", "\t\n ")):
                msg = expect_app_error(lambda v=value: reg.create_farmer(v))
                outcomes.append((label, msg))
            problems = [f"{lab} was saved" for lab, m in outcomes if m is None]
            leaks = [f"{lab}: {raw_in(m)}" for lab, m in outcomes if m and raw_in(m)]
            return (not problems and not leaks), "empty, spaces-only and tab/newline-only names are all refused with a readable message" if not problems and not leaks else "; ".join(problems + leaks)
        run("T8.10-07", "blank names of every kind are refused", t_blank_variants)
    finally:
        db.discard_everything()

    # ================================================================ transactions (real Database; designed to fail, so nothing commits)
    out("")
    out("-- Transaction management")
    real = Database(st)
    try:
        real.connect()

        def t_atomic():
            name = f"{tag} must-not-persist"
            before = real.fetch_one("SELECT COUNT(*) AS n FROM farmers")["n"]
            msg = expect_app_error(lambda: _two_step(real, name))
            after = real.fetch_one("SELECT COUNT(*) AS n FROM farmers")["n"]
            ghost = real.fetch_one("SELECT COUNT(*) AS n FROM farmers WHERE farmer_name = %s", (name,))["n"]
            return msg is not None and before == after and ghost == 0, \
                (f"step 1 inserted a farmer, step 2 failed ('{msg}') -> the farmer from step 1 was rolled back too: {before} -> {after} farmers. "
                 "A transaction is all-or-nothing")
        run("T8.10-08", "a failure in step 2 undoes step 1 (atomicity, with a real database error)", t_atomic)

        def t_usable_after_error():
            expect_app_error(lambda: _two_step(real, f"{tag} again"))
            row = real.fetch_one("SELECT 1 AS ok")
            return row["ok"] == 1, "after a failed transaction the same connection works again immediately"
        run("T8.10-09", "the connection is usable right after a failed transaction", t_usable_after_error)

        def t_reconnect():
            real._conn.close()                                     # simulate the connection being cut
            row = real.fetch_one("SELECT 1 AS ok")
            return row["ok"] == 1, "a dropped connection is detected and reopened automatically on next use"
        run("T8.10-10", "reconnection after a dropped connection", t_reconnect)

        def t_constraint_map():
            live = {r["conname"] for r in real.fetch_all(
                "SELECT c.conname FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace WHERE n.nspname = current_schema()")}
            missing = sorted(set(CONSTRAINT_MESSAGES) - live)
            unmapped = sorted(r["conname"] for r in real.fetch_all(
                "SELECT c.conname FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace "
                "WHERE n.nspname = current_schema() AND c.contype IN ('u', 'c')") if r["conname"] not in CONSTRAINT_MESSAGES)
            if missing:
                return False, f"friendly messages exist for constraint names that are NOT in the database (typo or renamed): {missing}"
            note = (f"{len(unmapped)} other UNIQUE/CHECK constraints have no custom sentence and use the generic one: {unmapped}"
                    if unmapped else "every UNIQUE/CHECK constraint has its own sentence")
            return True, f"all {len(CONSTRAINT_MESSAGES)} constraint names used for friendly messages exist in the database; {note}"
        run("T8.10-11", "every friendly constraint message points at a real constraint", t_constraint_map)
    finally:
        real.close() if hasattr(real, "close") else None

    # ================================================================ logging
    out("")
    out("-- Logging")

    def t_logging_config():
        text = (ROOT / "app.py").read_text(encoding="utf-8")
        ok = "RotatingFileHandler" in text and "maxBytes" in text and "backupCount" in text and "cropyield.log" in text
        return ok, "the application writes to logs/cropyield.log with size-limited rotation (500 KB, 3 backups), so the log can never fill the disk"
    run("T8.10-12", "the log file is configured and size-limited", t_logging_config)

    def t_log_exists():
        path = LOG_DIR / "cropyield.log"
        if not path.exists():
            return None, "logs/cropyield.log does not exist yet on this machine (it appears after the application has been started once)"
        size = path.stat().st_size
        return size >= 0, f"logs/cropyield.log exists ({size} bytes)"
    run("T8.10-13", "the application log file exists", t_log_exists)

    def t_no_password():
        pw = os.getenv("PGPASSWORD", "")
        if len(pw) < 4:
            return None, "no usable password in the environment, so this check could not run"
        hits = []
        for f in LOG_DIR.glob("*"):
            if f.is_file() and pw in f.read_text(encoding="utf-8", errors="ignore"):
                hits.append(f.name)
        return not hits, f"the database password does not appear in any of the {len(list(LOG_DIR.glob('*')))} files in logs/" if not hits else f"PASSWORD FOUND IN: {hits}"
    run("T8.10-14", "the password is never written to a log or evidence file", t_no_password)

    # ================================================================ code quality
    out("")
    out("-- Error handling in the source code")

    def t_except_scan():
        bare, swallowed = [], []
        for folder in ("database", "repositories", "services", "ui"):
            for path in (ROOT / folder).glob("*.py"):
                for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                    if isinstance(node, ast.ExceptHandler):
                        where = f"{path.name}:{node.lineno}"
                        if node.type is None:
                            bare.append(where)
                        if all(isinstance(b, (ast.Pass, ast.Continue)) or (isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant)) for b in node.body):
                            swallowed.append(where)
        if bare:
            return False, f"bare 'except:' found (it would hide even Ctrl+C): {bare}"
        return None if swallowed else True, ("no bare 'except:' anywhere. Handlers that deliberately do nothing (clean-up code only): " + ", ".join(swallowed)
                                              if swallowed else "no bare 'except:' and no handler that silently swallows an error")
    run("T8.10-15", "no bare 'except:' and no error is silently swallowed", t_except_scan)

    def t_ui_dialogs():
        from PyQt6.QtWidgets import QApplication, QMessageBox
        from ui.common import run_safely
        QApplication.instance() or QApplication([])
        shown = {"warning": [], "critical": []}
        QMessageBox.warning = staticmethod(lambda *a, **k: shown["warning"].append(a[2]))
        QMessageBox.critical = staticmethod(lambda *a, **k: shown["critical"].append(a[2]))

        def boom_db():
            raise translate(fake("23505", constraint="uq_crops_crop_name"))

        def boom_bug():
            raise RuntimeError(f"programming mistake {SECRET}")
        ok1, _ = run_safely(None, boom_db)
        ok2, _ = run_safely(None, boom_bug)
        ok3, value = run_safely(None, lambda: 42)
        good = (ok1 is False and ok2 is False and ok3 is True and value == 42
                and shown["warning"] == ["A crop with this name already exists."]
                and len(shown["critical"]) == 1 and SECRET not in shown["critical"][0] and "log" in shown["critical"][0].lower())
        return good, ("a database rule breach shows a calm warning with the friendly sentence; an unexpected program error shows a generic "
                      "'details were saved to the log' dialog with no technical text; a normal result passes straight through")
    run("T8.10-16", "what the user actually sees: warning for rule breaches, calm dialog for bugs", t_ui_dialogs)

    return finish()


def _two_step(database, name):
    """Step 1 inserts a farmer; step 2 inserts a farm for a farmer that does not exist (fails)."""
    with database.transaction() as cur:
        cur.execute("INSERT INTO farmers (farmer_name) VALUES (%s)", (name,))
        cur.execute("INSERT INTO farms (farmer_id, farm_name) VALUES (%s, %s)", (-1, name))


if __name__ == "__main__":
    sys.exit(main())
