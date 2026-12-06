"""Stage 8.5 verification: farmer, farm and plot management.

Run (read/write, but NOTHING is kept):
    uv run python tests/verify_8_5.py
Optional - also prove the "restricted delete" message with an administrator login
(the app login has no DELETE right, so only an admin can trigger that error):
    uv run python tests/verify_8_5.py --admin-user postgres
    (the password is read from CROPYIELD_ADMIN_PASSWORD or typed at a hidden prompt; it is never logged)
Skip the PyQt page checks:      add --no-ui

How it stays safe on your real database
---------------------------------------
Every write runs inside ONE outer transaction that is rolled back at the end, so no test farmer,
farm or plot is ever committed. (Identity counters do advance - harmless gaps in ID numbers.)
Each repository call still runs its own SQL exactly as the application does; only the final COMMIT
is replaced by a SAVEPOINT. Commit behaviour itself is covered by Stage 8.4 test T8.4-10.

Every test prints PASS or FAIL. A test that could not run prints SKIPPED with the reason.
SKIPPED is never counted as PASS. Evidence is saved to logs/verify_8_5_<timestamp>.log
"""
import dataclasses
import getpass
import logging
import os
import sys
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")      # no window is shown

from psycopg2.extras import RealDictCursor                    # noqa: E402

from config.settings import LOG_DIR, DbSettings               # noqa: E402
from database.connection import Database                      # noqa: E402
from database.exceptions import AppError, _foreign_key_message, translate   # noqa: E402
from repositories.registry_repository import RegistryRepository, like_pattern  # noqa: E402

lines: list = []
results: list = []
captured_log: list = []          # technical detail that the app writes to its log, kept out of the console


def out(text=""):
    print(text)
    lines.append(text)


def record(test_id, status, name, detail=""):
    results.append((test_id, status))
    out(f"[{status}] {test_id}  {name}" + (f"  -> {detail}" if detail else ""))


def run(test_id, name, fn):
    """fn returns (passed: bool, detail: str). Any exception is a FAIL, never a crash."""
    try:
        passed, detail = fn()
    except Exception as exc:                                   # noqa: BLE001
        record(test_id, "FAIL", name, f"{type(exc).__name__}: {exc}")
        return
    if passed is None:                                         # a finding to report, not a pass/fail
        record(test_id, "INFO", name, detail)
        return
    record(test_id, "PASS" if passed else "FAIL", name, detail)


def skip(test_id, name, reason):
    record(test_id, "SKIPPED", name, reason)


def info(test_id, name, detail):
    record(test_id, "INFO", name, detail)


class _Capture(logging.Handler):
    def emit(self, record_):
        captured_log.append(record_.getMessage())


for _name in ("cropyield.db", "cropyield.ui"):
    _lg = logging.getLogger(_name)
    _lg.addHandler(_Capture())
    _lg.setLevel(logging.INFO)
    _lg.propagate = False


class RollbackDatabase(Database):
    """Same SQL and same error translation as Database, but nothing is ever committed.

    transaction() = SAVEPOINT ... RELEASE on success / ROLLBACK TO SAVEPOINT + translate() on error.
    Database.ensure_connected() calls is_alive(), which issues a ROLLBACK, so it is overridden here.
    """

    def ensure_connected(self) -> None:
        if self._conn is None or self._conn.closed:
            self.connect()

    @contextmanager
    def transaction(self):
        self.ensure_connected()
        cur = self._conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("SAVEPOINT t85")
        try:
            yield cur
            cur.execute("RELEASE SAVEPOINT t85")
        except Exception as exc:                               # noqa: BLE001
            try:
                cur.execute("ROLLBACK TO SAVEPOINT t85")
            except Exception:                                  # noqa: BLE001
                pass
            raise translate(exc) from exc
        finally:
            cur.close()

    def discard_everything(self) -> None:
        if self._conn is not None and not self._conn.closed:
            self._conn.rollback()
            self._conn.close()


def expect_app_error(fn):
    """Return the user-facing message if fn() raises AppError, else None."""
    try:
        fn()
    except AppError as exc:
        return exc.user_message
    return None


def finish():
    fails = [t for t, s in results if s == "FAIL"]
    passed = sum(1 for _, s in results if s == "PASS")
    skipped = [t for t, s in results if s == "SKIPPED"]
    out("")
    out(f"RESULT: {passed} passed, {len(fails)} failed, {len(skipped)} skipped"
        + (f"  (failed: {', '.join(fails)})" if fails else "")
        + (f"  (skipped: {', '.join(skipped)})" if skipped else ""))
    out(f"App log entries produced by the intentional errors (kept out of the console): {len(captured_log)}")
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / f"verify_8_5_{datetime.now():%Y%m%d_%H%M%S}.log"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Evidence saved: {path}")
    return 1 if fails else 0


def main():
    admin_user = None
    if "--admin-user" in sys.argv:
        admin_user = sys.argv[sys.argv.index("--admin-user") + 1]
    want_ui = "--no-ui" not in sys.argv

    s = DbSettings.from_env()
    tag = f"ZZ-8.5 TEST {datetime.now():%H%M%S}"
    out(f"CropYield Stage 8.5 verification  {datetime.now():%Y-%m-%d %H:%M:%S}")
    out(f"Target: {s.user}@{s.host}:{s.port}/{s.dbname} schema={s.schema}")
    out(f"Test rows are named '{tag} ...' and are rolled back at the end (nothing is kept).")
    out("")

    db = RollbackDatabase(s)
    try:
        db.connect()
    except AppError as exc:
        record("T8.5-00", "FAIL", "connect with .env settings", exc.user_message)
        return finish()
    record("T8.5-00", "PASS", "connect with .env settings")
    repo = RegistryRepository(db)

    districts = db.fetch_all("SELECT district_id, district_name FROM districts WHERE is_active "
                             "ORDER BY district_id LIMIT 2")
    if not districts:
        record("T8.5-00b", "FAIL", "at least one active district exists (plots need one)", "none found")
        db.discard_everything()
        return finish()
    d1 = districts[0]
    d2 = districts[-1]
    ids = {}

    try:
        # ================================================================ FARMERS
        out("-- Farmers: create / rename / search")

        def t_farmer_create():
            ids["fa"] = repo.create_farmer(f"  {tag} Alpha  ")
            row = db.fetch_one("SELECT farmer_name, is_active FROM farmers WHERE farmer_id = %s", (ids["fa"],))
            return (row["farmer_name"] == f"{tag} Alpha" and row["is_active"] is True,
                    f"id {ids['fa']}, stored as '{row['farmer_name']}', active={row['is_active']}")
        run("T8.5-01a", "create farmer: name trimmed, active by default", t_farmer_create)

        def t_farmer_rename():
            repo.rename_farmer(ids["fa"], f" {tag} Alpha Renamed ")
            row = db.fetch_one("SELECT farmer_name FROM farmers WHERE farmer_id = %s", (ids["fa"],))
            return row["farmer_name"] == f"{tag} Alpha Renamed", f"now '{row['farmer_name']}'"
        run("T8.5-01b", "rename farmer", t_farmer_rename)

        def t_farmer_search():
            ids["fb"] = repo.create_farmer(f"{tag} Bravo")
            hit = repo.list_farmers(tag.lower())
            names = sorted(r["farmer_name"] for r in hit)
            return (names == [f"{tag} Alpha Renamed", f"{tag} Bravo"],
                    f"case-insensitive search for the tag returned {len(hit)} rows")
        run("T8.5-01c", "search farmers (case-insensitive, matches only the tag)", t_farmer_search)

        def t_like_escape():
            pct = repo.list_farmers("%")
            und = repo.list_farmers("_")
            ok = all("%" in r["farmer_name"] for r in pct) and all("_" in r["farmer_name"] for r in und)
            return (ok and like_pattern("50%_x\\") == "%50\\%\\_x\\\\%",
                    f"'%' matched {len(pct)} row(s), '_' matched {len(und)} row(s); wildcards are treated as text")
        run("T8.5-01d", "search text containing % and _ is not treated as a wildcard", t_like_escape)

        def t_blank_farmer():
            before = db.fetch_one("SELECT count(*) AS n FROM farmers")["n"]
            msg = expect_app_error(lambda: repo.create_farmer("   "))
            after = db.fetch_one("SELECT count(*) AS n FROM farmers")["n"]
            if msg is None:
                return None, (f"the database ACCEPTED a blank farmer name ({after - before} row, rolled back at the end). "
                              "The Add/Edit form blocks it, but the database has no rule against it")
            friendly = "violates" not in msg and "relation" not in msg
            return friendly and before == after, f"blank name rejected -> '{msg}'"
        run("T8.5-01e", "blank farmer name: rejected with a friendly message (or reported if the database allows it)", t_blank_farmer)

        # ================================================================ DUPLICATES
        out("")
        out("-- Duplicate warnings")

        def t_dupe_farmer():
            same = repo.similar_farmers(f"  {tag.upper()} alpha renamed ")
            self_excluded = repo.similar_farmers(f"{tag} Alpha Renamed", exclude_id=ids["fa"])
            other = repo.similar_farmers(f"{tag} Nobody Has This Name")
            return (len(same) == 1 and same[0]["farmer_id"] == ids["fa"] and not self_excluded and not other,
                    "case/space-insensitive match found; editing a farmer does not match itself; unrelated name clear")
        run("T8.5-02a", "duplicate farmer warning logic", t_dupe_farmer)

        def t_dupe_not_blocking():
            twin = repo.create_farmer(f"{tag} Alpha Renamed")
            n = len(repo.similar_farmers(f"{tag} Alpha Renamed"))
            return twin != ids["fa"] and n == 2, f"two people may share a name (warning only): {n} rows now match"
        run("T8.5-02b", "duplicate farmer is a warning, not a block (two people can share a name)", t_dupe_not_blocking)

        # ================================================================ FARMS
        out("")
        out("-- Farms: create / edit / hierarchy")

        def t_farm_create():
            ids["fm"] = repo.create_farm(ids["fa"], f"  {tag} Farm One ")
            row = next(r for r in repo.list_farms(tag) if r["farm_id"] == ids["fm"])
            return (row["farm_name"] == f"{tag} Farm One" and row["farmer_name"] == f"{tag} Alpha Renamed"
                    and row["active_plots"] == 0 and row["is_active"],
                    f"listed under farmer '{row['farmer_name']}', active_plots={row['active_plots']}")
        run("T8.5-03a", "create farm under a farmer; list shows responsible farmer", t_farm_create)

        def t_farm_dupe():
            here = repo.similar_farms(ids["fa"], f"{tag.lower()} farm one")
            other_farmer = repo.similar_farms(ids["fb"], f"{tag} Farm One")
            self_ex = repo.similar_farms(ids["fa"], f"{tag} Farm One", exclude_id=ids["fm"])
            return (len(here) == 1 and not other_farmer and not self_ex,
                    "duplicate is checked per farmer; the same farm name under another farmer is not flagged")
        run("T8.5-02c", "duplicate farm warning is scoped to the farmer", t_farm_dupe)

        def t_farm_edit():
            repo.update_farm(ids["fm"], ids["fb"], f"{tag} Farm One Edited")
            row = next(r for r in repo.list_farms(tag) if r["farm_id"] == ids["fm"])
            return (row["farmer_id"] == ids["fb"] and row["farm_name"] == f"{tag} Farm One Edited",
                    f"farm moved to farmer '{row['farmer_name']}' and renamed")
        run("T8.5-03b", "edit farm: rename and change responsible farmer", t_farm_edit)

        def t_farm_search_by_farmer():
            hit = [r["farm_id"] for r in repo.list_farms(f"{tag} Bravo")]
            return ids["fm"] in hit, "farm is found by searching its farmer's name"
        run("T8.5-03c", "search farms by farm name or farmer name", t_farm_search_by_farmer)

        # ================================================================ PLOTS
        out("")
        out("-- Plots: create / edit / unknown area")

        def t_plot_create():
            ids["pl"] = repo.create_plot(ids["fm"], d1["district_id"], f" {tag} Plot A ", " Njala Road ",
                                         Decimal("2.500"), "Loam")
            row = next(r for r in repo.list_plots(tag) if r["plot_id"] == ids["pl"])
            ok = (row["plot_name"] == f"{tag} Plot A" and row["locality"] == "Njala Road"
                  and row["plot_area_ha"] == Decimal("2.500") and row["farm_name"] == f"{tag} Farm One Edited"
                  and row["farmer_name"] == f"{tag} Bravo" and row["district_name"] == d1["district_name"]
                  and row["primary_soil_type"] == "Loam" and row["cycles"] == 0)
            return ok, (f"plot {ids['pl']} -> farm '{row['farm_name']}' -> farmer '{row['farmer_name']}', "
                        f"district {row['district_name']}, area {row['plot_area_ha']} ha")
        run("T8.5-04a", "create plot: values trimmed, hierarchy shown in the list", t_plot_create)

        def t_plot_unknown():
            pid = repo.create_plot(ids["fm"], d1["district_id"], f"{tag} Plot Unknown", "   ", None, "  ")
            row = db.fetch_one("SELECT plot_area_ha, locality, primary_soil_type FROM plots WHERE plot_id = %s", (pid,))
            ids["pu"] = pid
            return (row["plot_area_ha"] is None and row["locality"] is None and row["primary_soil_type"] is None,
                    "unknown area stored as NULL (not 0); blank locality and soil stored as NULL")
        run("T8.5-04b", "unknown area/locality/soil are stored as NULL, never zero or empty text", t_plot_unknown)

        def t_plot_bad_area():
            before = db.fetch_one("SELECT count(*) AS n FROM plots")["n"]
            zero = expect_app_error(lambda: repo.create_plot(ids["fm"], d1["district_id"], f"{tag} Zero", None, Decimal("0"), None))
            neg = expect_app_error(lambda: repo.create_plot(ids["fm"], d1["district_id"], f"{tag} Neg", None, Decimal("-1"), None))
            after = db.fetch_one("SELECT count(*) AS n FROM plots")["n"]
            good = "greater than zero" in (zero or "") and "greater than zero" in (neg or "")
            return good and before == after, f"zero -> '{zero}' | negative -> '{neg}' | rows unchanged={before == after}"
        run("T8.5-04c", "zero or negative plot area rejected with a friendly message, nothing saved", t_plot_bad_area)

        def t_plot_edit():
            repo.update_plot(ids["pl"], ids["fm"], d2["district_id"], f"{tag} Plot A2", "New Road", Decimal("3.000"), "Clay")
            row = next(r for r in repo.list_plots(tag) if r["plot_id"] == ids["pl"])
            return (row["plot_name"] == f"{tag} Plot A2" and row["district_name"] == d2["district_name"]
                    and row["plot_area_ha"] == Decimal("3.000") and row["primary_soil_type"] == "Clay",
                    f"renamed, district {row['district_name']}, area {row['plot_area_ha']}, soil {row['primary_soil_type']}")
        run("T8.5-04d", "edit plot: name, district, area, soil", t_plot_edit)

        def t_plot_search():
            by_district = {r["plot_id"] for r in repo.list_plots(d1["district_name"])}
            by_farmer = {r["plot_id"] for r in repo.list_plots(f"{tag} Bravo")}
            by_locality = {r["plot_id"] for r in repo.list_plots("New Road")}
            return (ids["pu"] in by_district and {ids["pl"], ids["pu"]} <= by_farmer and ids["pl"] in by_locality,
                    "plots found by district name, farmer name and locality")
        run("T8.5-04e", "search plots by plot, farm, farmer, district or locality", t_plot_search)

        def t_plot_dupe():
            same = repo.similar_plots(ids["fm"], f"{tag.lower()} plot a2")
            other_farm = repo.similar_plots(ids["fm"] + 10_000_000, f"{tag} Plot A2")
            self_ex = repo.similar_plots(ids["fm"], f"{tag} Plot A2", exclude_id=ids["pl"])
            return len(same) == 1 and not other_farm and not self_ex, "duplicate plot warning is scoped to the farm"
        run("T8.5-02d", "duplicate plot warning is scoped to the farm", t_plot_dupe)

        # ================================================================ RELATIONSHIPS
        out("")
        out("-- Farmer -> farm -> plot relationships")

        def t_counts():
            farmer = next(r for r in repo.list_farmers(f"{tag} Bravo"))
            farm = next(r for r in repo.list_farms(tag) if r["farm_id"] == ids["fm"])
            return (farmer["active_farms"] == 1 and farm["active_plots"] == 2,
                    f"farmer Bravo active_farms={farmer['active_farms']}; farm active_plots={farm['active_plots']}")
        run("T8.5-05a", "farmer and farm counts reflect the hierarchy below them", t_counts)

        def t_options():
            repo.set_farm_active(ids["fm"], False)
            default = {o["farm_id"] for o in repo.farm_options()}
            keep_current = {o["farm_id"] for o in repo.farm_options(include_id=ids["fm"])}
            repo.set_farm_active(ids["fm"], True)
            return (ids["fm"] not in default and ids["fm"] in keep_current,
                    "an inactive farm is not offered for new plots, but stays selectable when editing its own plot")
        run("T8.5-05b", "pick-lists hide inactive parents but keep the current one when editing", t_options)

        def t_options_farmer():
            repo.set_farmer_active(ids["fb"], False)
            default = {o["farmer_id"] for o in repo.farmer_options()}
            keep = {o["farmer_id"] for o in repo.farmer_options(include_id=ids["fb"])}
            repo.set_farmer_active(ids["fb"], True)
            return ids["fb"] not in default and ids["fb"] in keep, "same behaviour for the farmer pick-list"
        run("T8.5-05c", "farmer pick-list hides inactive farmers but keeps the current one", t_options_farmer)

        # ================================================================ ACTIVE / INACTIVE
        out("")
        out("-- Active / inactive behaviour")

        def t_deactivate_farmer():
            repo.set_farmer_active(ids["fb"], False)
            hidden = ids["fb"] not in {r["farmer_id"] for r in repo.list_farmers(tag)}
            shown = ids["fb"] in {r["farmer_id"] for r in repo.list_farmers(tag, include_inactive=True)}
            still_there = db.fetch_one("SELECT count(*) AS n FROM farmers WHERE farmer_id = %s", (ids["fb"],))["n"] == 1
            farm_active = db.fetch_one("SELECT is_active FROM farms WHERE farm_id = %s", (ids["fm"],))["is_active"]
            return (hidden and shown and still_there and farm_active is True,
                    "hidden by default, visible with 'Show inactive', row kept; its farm is NOT deactivated automatically")
        run("T8.5-06a", "deactivate farmer: hidden, history kept, no cascade", t_deactivate_farmer)

        def t_reactivate_farmer():
            repo.set_farmer_active(ids["fb"], True)
            return ids["fb"] in {r["farmer_id"] for r in repo.list_farmers(tag)}, "back in the default list"
        run("T8.5-06b", "reactivate farmer", t_reactivate_farmer)

        def t_deactivate_farm():
            repo.set_farm_active(ids["fm"], False)
            default = ids["fm"] not in {r["farm_id"] for r in repo.list_farms(tag)}
            with_inactive = ids["fm"] in {r["farm_id"] for r in repo.list_farms(tag, include_inactive=True)}
            plot_active = db.fetch_one("SELECT is_active FROM plots WHERE plot_id = %s", (ids["pl"],))["is_active"]
            return (default and with_inactive and plot_active is True,
                    "farm hidden by default; its plots are NOT deactivated automatically (documented behaviour)")
        run("T8.5-06c", "deactivate farm: hidden, history kept, no cascade", t_deactivate_farm)

        def t_deactivate_plot_under_inactive_farm():
            repo.set_plot_active(ids["pl"], False)
            row = db.fetch_one("SELECT is_active FROM plots WHERE plot_id = %s", (ids["pl"],))
            return row["is_active"] is False, "deactivating a plot is always allowed"
        run("T8.5-06d", "deactivate plot (parent farm is inactive)", t_deactivate_plot_under_inactive_farm)

        # ================================================================ REACTIVATION GUARD
        out("")
        out("-- Plot-reactivation guard")

        def t_guard_blocks():
            msg = expect_app_error(lambda: repo.set_plot_active(ids["pl"], True))
            row = db.fetch_one("SELECT is_active FROM plots WHERE plot_id = %s", (ids["pl"],))
            ok = (msg is not None and f"{tag} Farm One Edited" in msg and "Reactivate the farm first" in msg
                  and row["is_active"] is False)
            return ok, f"blocked -> '{msg}'; plot still inactive={row['is_active'] is False}"
        run("T8.5-07a", "reactivating a plot is blocked while its farm is inactive", t_guard_blocks)

        def t_guard_allows_after_farm():
            repo.set_farm_active(ids["fm"], True)
            repo.set_plot_active(ids["pl"], True)
            row = db.fetch_one("SELECT is_active FROM plots WHERE plot_id = %s", (ids["pl"],))
            return row["is_active"] is True, "farm reactivated first, then the plot reactivates"
        run("T8.5-07b", "plot reactivates normally once the farm is active again", t_guard_allows_after_farm)

        def t_guard_noop_and_missing():
            repo.set_plot_active(ids["pl"], True)       # already active, active parent: no error
            msg = expect_app_error(lambda: repo.set_plot_active(-1, True))
            return msg is not None and "no longer exists" in msg, f"unknown plot id -> '{msg}'"
        run("T8.5-07c", "re-activating an already-active plot is harmless; a missing plot gives a clear message", t_guard_noop_and_missing)

        # ================================================================ FK TRANSLATION
        out("")
        out("-- Foreign-key error wording (the 8.5 bug)")

        def t_fk_missing_farmer():
            msg = expect_app_error(lambda: repo.create_farm(-1, f"{tag} Orphan"))
            ok = msg is not None and "farmer no longer exists" in msg and "cannot be removed" not in msg
            return ok, f"'{msg}'"
        run("T8.5-08a", "farm with a missing parent farmer -> 'no longer exists', NOT 'cannot be removed'", t_fk_missing_farmer)

        def t_fk_missing_farm_or_district():
            m_farm = expect_app_error(lambda: repo.create_plot(-1, d1["district_id"], f"{tag} Orphan", None, None, None))
            m_dist = expect_app_error(lambda: repo.create_plot(ids["fm"], -1, f"{tag} Orphan", None, None, None))
            ok = (m_farm is not None and "farm no longer exists" in m_farm
                  and m_dist is not None and "district no longer exists" in m_dist
                  and "cannot be removed" not in m_farm + m_dist)
            return ok, f"missing farm -> '{m_farm}' | missing district -> '{m_dist}'"
        run("T8.5-08b", "plot with a missing parent farm / district names the right parent", t_fk_missing_farm_or_district)

        def t_fk_text_cases():
            D = lambda **k: SimpleNamespace(**{"message_detail": None, "message_primary": None, **k})
            a = _foreign_key_message(D(message_detail='Key (farmer_id)=(5) is not present in table "farmers".'))
            b = _foreign_key_message(D(message_detail='Key (farmer_id)=(5) is still referenced from table "farms".'))
            c = _foreign_key_message(D(message_primary='insert or update on table "farms" violates foreign key constraint "x"'))
            d = _foreign_key_message(D(message_primary='update or delete on table "farmers" violates foreign key constraint "x"'))
            e = _foreign_key_message(D(message_primary="mensaje en otro idioma"))
            ok = ("farmer no longer exists" in a and "still linked to farms" in b and "no longer exists" in c
                  and "cannot be removed" in d and "conflicts" in e and "cannot be removed" not in e
                  and "(5)" not in a + b)
            return ok, "five message paths checked, including an unknown/other-language server message; key values never shown"
        run("T8.5-08c", "message chosen for each foreign-key situation (no database needed)", t_fk_text_cases)

        def t_app_cannot_delete():
            def attempt():
                with db.transaction() as cur:
                    cur.execute("DELETE FROM farmers WHERE farmer_id = %s", (ids["fa"],))
            msg = expect_app_error(attempt)
            return msg is not None and "not allowed" in msg, f"'{msg}'"
        run("T8.5-08d", "the application login cannot delete a farmer (Stage 8.4 hardening)", t_app_cannot_delete)

        # ================================================================ RESTRICTED DELETE (admin only)
        admin_db = None
        if admin_user:
            pwd = os.getenv("CROPYIELD_ADMIN_PASSWORD") or getpass.getpass(f"Password for admin login '{admin_user}' (hidden): ")
            admin_db = RollbackDatabase(dataclasses.replace(s, user=admin_user, password=pwd))
            try:
                admin_db.connect()
            except AppError as exc:
                admin_db = None
                skip("T8.5-08e", "restricted-delete wording with an admin login", f"admin login failed: {exc.user_message}")
        else:
            skip("T8.5-08e", "restricted delete (parent that still has children) shows the 'linked' message",
                 "needs an admin login: run again with --admin-user postgres")
            skip("T8.5-08f", "restricted delete of a farm that still has plots", "needs --admin-user")
        if admin_db is not None:
            arepo = RegistryRepository(admin_db)

            def t_restrict_farmer():
                fid = arepo.create_farmer(f"{tag} AdminFarmer")
                arepo.create_farm(fid, f"{tag} AdminFarm")

                def attempt():
                    with admin_db.transaction() as cur:
                        cur.execute("DELETE FROM farmers WHERE farmer_id = %s", (fid,))
                msg = expect_app_error(attempt)
                ok = msg is not None and "still linked to farms" in msg and "inactive" in msg and "no longer exists" not in msg
                return ok, f"'{msg}'"
            run("T8.5-08e", "delete a farmer who still has farms -> 'still linked to farms' (restricted delete)", t_restrict_farmer)

            def t_restrict_farm():
                fid = arepo.create_farmer(f"{tag} AdminFarmer2")
                farm = arepo.create_farm(fid, f"{tag} AdminFarm2")
                arepo.create_plot(farm, d1["district_id"], f"{tag} AdminPlot", None, None, None)

                def attempt():
                    with admin_db.transaction() as cur:
                        cur.execute("DELETE FROM farms WHERE farm_id = %s", (farm,))
                msg = expect_app_error(attempt)
                return (msg is not None and "still linked to plots" in msg and "no longer exists" not in msg), f"'{msg}'"
            run("T8.5-08f", "delete a farm that still has plots -> 'still linked to plots'", t_restrict_farm)
            admin_db.discard_everything()

        # ================================================================ UI LAYER
        out("")
        out("-- Pages and forms (offscreen, no window shown; dialogs are validated, not clicked)")
        if not want_ui:
            skip("T8.5-09", "page checks", "--no-ui was given")
        else:
            ui_checks(repo, db, ids, tag, d1)
    finally:
        db.discard_everything()
        out("")
        out("All test rows were rolled back; the database was left unchanged.")

    return finish()


def ui_checks(repo, db, ids, tag, d1):
    from PyQt6.QtWidgets import QApplication, QMessageBox

    from ui.dialogs import FarmerForm, FarmForm, PlotForm
    from ui.farmers_page import FarmersPage
    from ui.farms_page import FarmsPage
    from ui.plots_page import PlotsPage
    from ui.theme import STYLE

    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)

    shown = {"question": [], "warning": [], "info": [], "critical": []}
    answer = {"question": QMessageBox.StandardButton.Yes}
    QMessageBox.question = staticmethod(lambda *a, **k: (shown["question"].append(a[2] if len(a) > 2 else ""), answer["question"])[1])
    QMessageBox.warning = staticmethod(lambda *a, **k: shown["warning"].append(a[2] if len(a) > 2 else ""))
    QMessageBox.information = staticmethod(lambda *a, **k: shown["info"].append(a[2] if len(a) > 2 else ""))
    QMessageBox.critical = staticmethod(lambda *a, **k: shown["critical"].append(a[2] if len(a) > 2 else ""))

    def page(cls, term=tag):
        p = cls(repo)
        p.search.setText(term)
        p.refresh()
        return p

    def t_pages_load():
        fp, mp, pp = page(FarmersPage), page(FarmsPage), page(PlotsPage)
        return (fp.table.rowCount() == len(fp.rows) >= 2 and mp.table.rowCount() == len(mp.rows) >= 1
                and pp.table.rowCount() == len(pp.rows) >= 2,
                f"Farmers {fp.table.rowCount()} rows, Farms {mp.table.rowCount()}, Plots {pp.table.rowCount()} "
                f"(live data matching the test tag)")
    run("T8.5-09a", "Farmers, Farms and Plots pages load rows from the live repository", t_pages_load)

    def t_inactive_toggle():
        repo.set_farmer_active(ids["fb"], False)
        fp = page(FarmersPage)
        before = fp.table.rowCount()
        fp.show_inactive.setChecked(True)
        after = fp.table.rowCount()
        row_idx = next(i for i, r in enumerate(fp.rows) if r["farmer_id"] == ids["fb"])
        fp.table.selectRow(row_idx)
        label = fp.toggle_btn.text()
        status = fp.table.item(row_idx, 3).text()
        repo.set_farmer_active(ids["fb"], True)
        return (after == before + 1 and label == "Reactivate" and status == "Inactive",
                f"'Show inactive' adds the hidden row ({before} -> {after}); button reads '{label}'; status '{status}'")
    run("T8.5-09b", "Farmers page: 'Show inactive' reveals inactive rows and the button becomes Reactivate", t_inactive_toggle)

    def t_deactivate_warning():
        shown["question"].clear()
        fp = page(FarmersPage)
        i = next(i for i, r in enumerate(fp.rows) if r["farmer_id"] == ids["fb"])
        fp.table.selectRow(i)
        fp.on_toggle()
        asked = shown["question"][-1] if shown["question"] else ""
        state = db.fetch_one("SELECT is_active FROM farmers WHERE farmer_id = %s", (ids["fb"],))["is_active"]
        repo.set_farmer_active(ids["fb"], True)
        return ("active farm(s)" in asked and state is False,
                f"asked: '{asked[:90]}...' and the farmer was deactivated after Yes")
    run("T8.5-09c", "deactivating a farmer with active farms asks for confirmation first", t_deactivate_warning)

    def t_cancel():
        shown["question"].clear()
        answer["question"] = QMessageBox.StandardButton.No
        fp = page(FarmersPage)
        i = next(i for i, r in enumerate(fp.rows) if r["farmer_id"] == ids["fb"])
        fp.table.selectRow(i)
        fp.on_toggle()
        answer["question"] = QMessageBox.StandardButton.Yes
        state = db.fetch_one("SELECT is_active FROM farmers WHERE farmer_id = %s", (ids["fb"],))["is_active"]
        return state is True, "answering No leaves the farmer active"
    run("T8.5-09d", "answering No to the deactivate prompt changes nothing", t_cancel)

    def t_ui_guard():
        repo.set_farm_active(ids["fm"], False)
        repo.set_plot_active(ids["pl"], False)
        shown["warning"].clear()
        pp = PlotsPage(repo)
        pp.search.setText(tag)
        pp.show_inactive.setChecked(True)
        pp.refresh()
        i = next(i for i, r in enumerate(pp.rows) if r["plot_id"] == ids["pl"])
        pp.table.selectRow(i)
        label = pp.toggle_btn.text()
        pp.on_toggle()
        warned = shown["warning"][-1] if shown["warning"] else ""
        state = db.fetch_one("SELECT is_active FROM plots WHERE plot_id = %s", (ids["pl"],))["is_active"]
        repo.set_farm_active(ids["fm"], True)
        pp.refresh()
        i = next(i for i, r in enumerate(pp.rows) if r["plot_id"] == ids["pl"])
        pp.table.selectRow(i)
        pp.on_toggle()
        after = db.fetch_one("SELECT is_active FROM plots WHERE plot_id = %s", (ids["pl"],))["is_active"]
        ok = (label == "Reactivate" and "Reactivate the farm first" in warned and state is False and after is True)
        return ok, f"blocked with a warning dialog ('{warned[:70]}...'), then succeeded after the farm was reactivated"
    run("T8.5-09e", "Plots page: Reactivate is blocked with a clear dialog while the farm is inactive", t_ui_guard)

    def t_forms():
        fm = FarmerForm(None)
        blank = fm.validate()
        fm.name_edit.setText("  Test Name ")
        named = fm.validate() is None and fm.name() == "Test Name"
        ff = FarmForm(None, [])
        no_farmer = ff.validate()
        ff2 = FarmForm(None, [dict(farmer_id=1, farmer_name="X")])
        ff2.name_edit.setText("  ")
        no_name = ff2.validate()
        pf = PlotForm(None, [dict(farm_id=1, farm_name="F", farmer_name="X")], [dict(district_id=1, district_name="D")], ["Loam"])
        pf.name_edit.setText(" P ")
        unknown = pf.values()
        pf.area.setValue(1.2345)
        known = pf.values()
        pf_nofarm = PlotForm(None, [], [dict(district_id=1, district_name="D")], [])
        ok = bool(blank and named and no_farmer and no_name and unknown[4] is None and unknown[2] == "P"
                  and known[4] in (Decimal("1.234"), Decimal("1.235")) and pf_nofarm.validate())
        return ok, (f"blank name -> '{blank}'; no farmer -> '{no_farmer}'; plot area 'Unknown' -> {unknown[4]}; "
                          f"1.2345 -> {known[4]}; plot with no farms -> '{pf_nofarm.validate()}'")
    run("T8.5-09f", "add/edit form validation (blank names, no parent, unknown area becomes None)", t_forms)

    info("T8.5-09g", "dialog buttons", "Save/Cancel clicks were not simulated; see the manual walkthrough for the real window")


if __name__ == "__main__":
    sys.exit(main())
