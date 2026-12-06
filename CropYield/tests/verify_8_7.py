"""Stage 8.7 verification: harvest recording through sp_record_harvest.

Run (writes inside one transaction that is rolled back - nothing is kept):
    uv run python tests/verify_8_7.py

Same safety design as verify_8_5.py / verify_8_6.py. The database (procedure, triggers, constraints, views)
is the authority. Where the exact wording of a trigger message is not known to this script, the test checks
that the harvest was REJECTED, that NOTHING was stored, and that the user saw a sentence, not raw PostgreSQL text.

PASS = executed and correct. FAIL = executed and wrong. SKIPPED = could not run (reason shown).
INFO = an observation about how your database behaves. Evidence: logs/verify_8_7_<timestamp>.log
"""
import ast
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import LOG_DIR, DbSettings                              # noqa: E402
from database.exceptions import AppError                                      # noqa: E402
from repositories.production_repository import ProductionRepository           # noqa: E402
from repositories.registry_repository import RegistryRepository               # noqa: E402
from tests.verify_8_5 import RollbackDatabase, expect_app_error               # noqa: E402

lines: list = []
results: list = []
D = date
TOL = Decimal("0.0001")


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


def looks_raw(msg: str) -> bool:
    return any(w in msg.lower() for w in ("violates", "relation", "constraint", "sqlstate", "psycopg"))


def close(a, b) -> bool:
    return a is not None and b is not None and abs(Decimal(a) - Decimal(b)) <= TOL


def static_scan():
    """T8.7-15: harvests are written ONLY by CALL sp_record_harvest - no direct SQL writes to production_records."""
    direct, call_found = [], False
    for folder in ("repositories", "ui"):
        for path in (ROOT / folder).glob("*.py"):
            text = path.read_text(encoding="utf-8")
            tree = ast.parse(text)
            for node in ast.walk(tree):
                if isinstance(node, ast.Constant) and isinstance(node.value, str):
                    low = " ".join(node.value.lower().split())
                    if "insert into production_records" in low or "update production_records" in low \
                            or "delete from production_records" in low:
                        direct.append(f"{path.name}:{node.lineno}")
                    if "call sp_record_harvest" in low:
                        call_found = True
    return direct, call_found


def finish():
    fails = [t for t, s in results if s == "FAIL"]
    passed = sum(1 for _, s in results if s == "PASS")
    skipped = [t for t, s in results if s == "SKIPPED"]
    out("")
    out(f"RESULT: {passed} passed, {len(fails)} failed, {len(skipped)} skipped"
        + (f"  (failed: {', '.join(fails)})" if fails else "")
        + (f"  (skipped: {', '.join(skipped)})" if skipped else ""))
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / f"verify_8_7_{datetime.now():%Y%m%d_%H%M%S}.log"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Evidence saved: {path}")
    return 1 if fails else 0


def main():
    s = DbSettings.from_env()
    tag = f"ZZ-8.7 TEST {datetime.now():%H%M%S}"
    out(f"CropYield Stage 8.7 verification  {datetime.now():%Y-%m-%d %H:%M:%S}")
    out(f"Target: {s.user}@{s.host}:{s.port}/{s.dbname} schema={s.schema}")
    out(f"Test rows are named '{tag} ...' and are rolled back at the end (nothing is kept).")
    out("")

    db = RollbackDatabase(s)
    try:
        db.connect()
    except AppError as exc:
        record("T8.7-00", "FAIL", "connect with .env settings", exc.user_message)
        return finish()
    record("T8.7-00", "PASS", "connect with .env settings")
    reg, prod = RegistryRepository(db), ProductionRepository(db)
    ids: dict = {}

    def records_for(planting_id):
        return db.fetch_all("SELECT * FROM production_records WHERE planting_id = %s", (planting_id,))

    def total_records():
        return db.fetch_one("SELECT count(*) AS n FROM production_records")["n"]

    try:
        # ---------------------------------------------------------------- test hierarchy
        district = db.fetch_one("SELECT district_id FROM districts WHERE is_active ORDER BY district_id LIMIT 1")
        variety = next((v for c in prod.crop_options() for v in prod.variety_options(c["crop_id"])), None)
        if district is None or variety is None:
            record("T8.7-00b", "FAIL", "reference data exists (an active district and a crop variety)", "missing")
            return finish()
        farmer = reg.create_farmer(f"{tag} Farmer")
        farm = reg.create_farm(farmer, f"{tag} Farm")
        plot = reg.create_plot(farm, district["district_id"], f"{tag} Plot", None, Decimal("20.000"), None)
        season = prod.create_season(tag, 2030)
        cycle = prod.create_cycle(plot, season, D(2030, 3, 1), D(2030, 9, 30), None)

        def new_planting(area="4.000", when=D(2030, 3, 10)):
            return prod.create_planting(cycle, variety["variety_id"], when, Decimal(area), None, "Rainfed", "Conventional", None, None, None)

        # ================================================================ yield function
        out("-- The yield function (documented test cases)")

        def t_function():
            cases = [((6000, "1.7"), "3.5294"), ((0, "1.0"), "0.0000"), ((None, "1.0"), None), ((6000, "0"), None), ((-1, "1.0"), None)]
            got = []
            for (kg, area), expected in cases:
                row = db.fetch_one("SELECT fn_calculate_actual_yield(%s::numeric, %s::numeric) AS y", (kg, area))
                got.append(row["y"])
                if expected is None:
                    if row["y"] is not None:
                        return False, f"({kg}, {area}) returned {row['y']}, expected NULL"
                elif not close(row["y"], expected):
                    return False, f"({kg}, {area}) returned {row['y']}, expected {expected}"
            return True, f"all 5 documented cases correct: {[None if g is None else str(g) for g in got]}"
        run("T8.7-01", "fn_calculate_actual_yield returns the documented values", t_function)

        # ================================================================ pending vs harvested
        out("")
        out("-- Awaiting harvest, normal harvest, zero production")

        def t_pending():
            ids["p1"] = new_planting("2.000")
            pending = {r["planting_id"] for r in prod.list_harvest_rows("PENDING", tag)}
            done = {r["planting_id"] for r in prod.list_harvest_rows("DONE", tag)}
            st = prod.planting_status(ids["p1"])
            return (ids["p1"] in pending and ids["p1"] not in done and st["harvest_status"] == "NOT HARVESTED"
                    and st["actual_yield_t_ha"] is None and not records_for(ids["p1"]),
                    "a new planting is NOT HARVESTED: listed as awaiting, no production record, no yield")
        run("T8.7-02", "a new planting is 'NOT HARVESTED' and appears under awaiting harvest", t_pending)

        def t_normal():
            notices = prod.record_harvest(ids["p1"], D(2030, 8, 20), Decimal("1.700"), Decimal("6000"), "  Good harvest  ")
            st = prod.planting_status(ids["p1"])
            rec = records_for(ids["p1"])
            pending = {r["planting_id"] for r in prod.list_harvest_rows("PENDING", tag)}
            done = {r["planting_id"] for r in prod.list_harvest_rows("DONE", tag)}
            planted_based = Decimal(6000) / 1000 / Decimal("2.000")
            ok = (len(rec) == 1 and st["harvest_status"] == "HARVESTED" and close(st["actual_yield_t_ha"], "3.5294")
                  and not close(st["actual_yield_t_ha"], planted_based)
                  and ids["p1"] in done and ids["p1"] not in pending and len(notices) >= 1)
            return ok, (f"status '{st['harvest_status']}', yield {st['actual_yield_t_ha']} t/ha (ACTUAL area 1.7 ha; "
                        f"using the planted area 2.0 ha would wrongly give {planted_based}); database said: {notices}")
        run("T8.7-03", "record a harvest through sp_record_harvest: HARVESTED, yield from the ACTUAL harvested area", t_normal)

        def t_notes():
            rec = records_for(ids["p1"])[0]
            ids["p_blank"] = new_planting("1.000")
            prod.record_harvest(ids["p_blank"], D(2030, 8, 21), Decimal("1.000"), Decimal("500"), "   ")
            blank = records_for(ids["p_blank"])[0]
            return (rec["production_notes"] == "Good harvest" and blank["production_notes"] is None,
                    "notes are trimmed when given and stored as NULL when blank")
        run("T8.7-04", "production notes: trimmed, and blank notes stored as NULL", t_notes)

        def t_zero():
            ids["p0"] = new_planting("1.000")
            prod.record_harvest(ids["p0"], D(2030, 8, 22), Decimal("1.000"), Decimal("0"), "Crop failed")
            st = prod.planting_status(ids["p0"])
            rec = records_for(ids["p0"])
            pending = {r["planting_id"] for r in prod.list_harvest_rows("PENDING", tag)}
            done = {r["planting_id"] for r in prod.list_harvest_rows("DONE", tag)}
            ok = (len(rec) == 1 and rec[0]["harvested_production_kg"] == 0 and st["harvest_status"] == "HARVESTED - ZERO PRODUCTION"
                  and st["actual_yield_t_ha"] is not None and close(st["actual_yield_t_ha"], 0)
                  and ids["p0"] in done and ids["p0"] not in pending)
            return ok, (f"zero kilograms is a COMPLETED harvest: status '{st['harvest_status']}', yield {st['actual_yield_t_ha']}; "
                        "it is not listed as awaiting harvest")
        run("T8.7-05", "zero-kilogram harvest is 'HARVESTED - ZERO PRODUCTION' (yield 0), never 'NOT HARVESTED'", t_zero)

        def t_distinct():
            statuses = {r["planting_id"]: r["harvest_status"] for r in prod.list_harvest_rows("ALL", tag)}
            ids["p_pending"] = new_planting("1.000")
            statuses = {r["planting_id"]: r["harvest_status"] for r in prod.list_harvest_rows("ALL", tag)}
            vals = {statuses[ids["p_pending"]], statuses[ids["p0"]], statuses[ids["p1"]]}
            return vals == {"NOT HARVESTED", "HARVESTED - ZERO PRODUCTION", "HARVESTED"}, \
                f"three different statuses in one cycle: {sorted(vals)}"
        run("T8.7-06", "the three statuses stay distinct side by side", t_distinct)

        # ================================================================ rejected harvests
        out("")
        out("-- Harvests that must be refused")

        def rejected(planting, when, area, kg):
            before = total_records()
            msg = expect_app_error(lambda: prod.record_harvest(planting, when, area, kg, None))
            return msg, total_records() == before and not records_for(planting)

        def t_duplicate():
            first_before = records_for(ids["p1"])[0]
            before = total_records()
            msg = expect_app_error(lambda: prod.record_harvest(ids["p1"], D(2030, 8, 25), Decimal("1.000"), Decimal("999"), None))
            rec = records_for(ids["p1"])
            ok = (msg is not None and "already been recorded" in msg and len(rec) == 1 and total_records() == before
                  and rec[0]["harvested_production_kg"] == first_before["harvested_production_kg"])
            return ok, f"second harvest for the same planting -> '{msg}'; the original record is unchanged"
        run("T8.7-07", "a second harvest for the same planting is refused; the first record is untouched", t_duplicate)

        def t_negative():
            p = new_planting("1.000")
            msg, clean = rejected(p, D(2030, 8, 20), Decimal("1.000"), Decimal("-5"))
            return msg is not None and "cannot be negative" in msg and clean, f"negative production -> '{msg}'; nothing saved"
        run("T8.7-08", "negative production is refused", t_negative)

        def t_area():
            p = new_planting("1.000")
            m0, c0 = rejected(p, D(2030, 8, 20), Decimal("0"), Decimal("100"))
            m1, c1 = rejected(p, D(2030, 8, 20), Decimal("-1"), Decimal("100"))
            ok = m0 is not None and m1 is not None and "greater than zero" in m0 + m1 and c0 and c1
            return ok, f"zero area -> '{m0}' | negative area -> '{m1}'; nothing saved"
        run("T8.7-09", "harvested area of zero or less is refused", t_area)

        def t_before_planting():
            p = new_planting("1.000", D(2030, 4, 10))
            msg, clean = rejected(p, D(2030, 4, 9), Decimal("1.000"), Decimal("100"))
            return msg is not None and not looks_raw(msg) and clean, f"harvest the day before planting -> '{msg}'; nothing saved"
        run("T8.7-10", "harvest date before the planting date is refused", t_before_planting)

        def t_after_cycle_end():
            p = new_planting("1.000")
            msg, clean = rejected(p, D(2030, 10, 1), Decimal("1.000"), Decimal("100"))
            boundary = expect_app_error(lambda: prod.record_harvest(p, D(2030, 9, 30), Decimal("1.000"), Decimal("100"), None))
            return (msg is not None and not looks_raw(msg) and clean,
                    f"harvest after the cycle end (2030-09-30) -> '{msg}'; harvest ON the end date: "
                    + ("accepted (inclusive)" if boundary is None else f"refused -> '{boundary}'"))
        run("T8.7-11", "harvest date after the production-cycle end date is refused", t_after_cycle_end)

        def t_area_over_planted():
            p = new_planting("2.000")
            msg, clean = rejected(p, D(2030, 8, 20), Decimal("2.001"), Decimal("100"))
            equal = expect_app_error(lambda: prod.record_harvest(p, D(2030, 8, 20), Decimal("2.000"), Decimal("100"), None))
            return (msg is not None and not looks_raw(msg) and clean and equal is None,
                    f"2.001 ha harvested from 2.000 ha planted -> '{msg}'; harvesting exactly the planted area is accepted")
        run("T8.7-12", "harvested area larger than the planted area is refused (equal is accepted)", t_area_over_planted)

        def t_missing_planting():
            before = total_records()
            msg = expect_app_error(lambda: prod.record_harvest(-1, D(2030, 8, 20), Decimal("1.000"), Decimal("100"), None))
            wrong = ("cannot be removed", "conflicts with a related record")
            return (msg is not None and not looks_raw(msg) and not any(w in msg for w in wrong) and total_records() == before,
                    f"harvest for a planting that does not exist -> '{msg}'")
        run("T8.7-13", "harvest for a missing planting gives a clear message", t_missing_planting)

        def t_failed_leaves_pending():
            p = new_planting("1.000")
            for args in ((D(2030, 8, 20), Decimal("1.000"), Decimal("-1")), (D(2030, 8, 20), Decimal("0"), Decimal("1")),
                         (D(2029, 1, 1), Decimal("1.000"), Decimal("1"))):
                expect_app_error(lambda a=args: prod.record_harvest(p, *a, None))
            then = expect_app_error(lambda: prod.record_harvest(p, D(2030, 8, 20), Decimal("1.000"), Decimal("250"), None))
            st = prod.planting_status(p)
            return (then is None and st["harvest_status"] == "HARVESTED" and len(records_for(p)) == 1,
                    "three failed attempts left the planting NOT HARVESTED; a correct attempt afterwards then succeeded (rollback works)")
        run("T8.7-14", "failed attempts leave no partial data, and the planting can still be harvested correctly", t_failed_leaves_pending)

        # ================================================================ design rules
        out("")
        out("-- Design rules")

        def t_single_entry():
            direct, call_found = static_scan()
            return not direct and call_found, ("harvests are written only by CALL sp_record_harvest" if not direct and call_found
                                              else f"direct writes found: {direct}; CALL found: {call_found}")
        run("T8.7-15", "no code writes to production_records directly; harvests go through sp_record_harvest", t_single_entry)

        def t_weighted():
            a = new_planting("1.000")
            b = new_planting("4.000")
            prod.record_harvest(a, D(2030, 8, 23), Decimal("1.000"), Decimal("6000"), None)      # 6.0 t/ha
            prod.record_harvest(b, D(2030, 8, 23), Decimal("4.000"), Decimal("1000"), None)      # 0.25 t/ha
            ya = prod.planting_status(a)["actual_yield_t_ha"]
            yb = prod.planting_status(b)["actual_yield_t_ha"]
            weighted = (Decimal(7000) / 1000) / Decimal(5)       # total tonnes / total ACTUAL area
            mean = (Decimal(ya) + Decimal(yb)) / 2
            sql = db.fetch_one("SELECT (SUM(harvested_production_kg)/1000.0)/SUM(actual_harvested_area_ha) AS w FROM production_records "
                               "WHERE planting_id IN (%s, %s)", (a, b))["w"]
            ok = close(sql, weighted) and not close(weighted, mean)
            return ok, (f"two harvests: {ya} and {yb} t/ha. Weighted yield {weighted} (total tonnes / total actual area) is not the "
                        f"simple average {mean}. The dashboard figure is checked against this rule in Stage 8.8")
        run("T8.7-16", "weighted yield = total tonnes / total ACTUAL area (not the average of yields)", t_weighted)

        def t_cycle_pending():
            row = next(r for r in prod.list_cycles(tag) if r["cycle_id"] == cycle)
            harvested = db.fetch_one("SELECT count(*) AS n FROM production_records pr JOIN crop_plantings cp USING (planting_id) WHERE cp.cycle_id = %s", (cycle,))["n"]
            return row["pending"] == row["plantings"] - harvested and harvested >= 4, \
                f"cycle shows {row['plantings']} plantings, {row['pending']} still awaiting harvest, {harvested} harvested"
        run("T8.7-17", "cycle list pending count falls as harvests are recorded", t_cycle_pending)

        def t_filter_partition():
            allr = {r["planting_id"] for r in prod.list_harvest_rows("ALL", tag)}
            pend = {r["planting_id"] for r in prod.list_harvest_rows("PENDING", tag)}
            done = {r["planting_id"] for r in prod.list_harvest_rows("DONE", tag)}
            by_farmer = {r["planting_id"] for r in prod.list_harvest_rows("ALL", f"{tag} Farmer")}
            return (pend | done == allr and not (pend & done) and by_farmer == allr and len(allr) >= 8,
                    f"{len(allr)} plantings = {len(pend)} awaiting + {len(done)} harvested, no overlap; search by farmer name works")
        run("T8.7-18", "Awaiting / Harvested / All filters split the list correctly, with no overlap", t_filter_partition)

        def t_app_cannot_delete():
            def attempt():
                with db.transaction() as cur:
                    cur.execute("DELETE FROM production_records WHERE planting_id = %s", (ids["p1"],))
            msg = expect_app_error(attempt)
            return msg is not None and "not allowed" in msg and len(records_for(ids["p1"])) == 1, f"'{msg}'"
        run("T8.7-19", "the application login cannot delete a harvest record (Stage 8.4 hardening)", t_app_cannot_delete)

        out("")
        record("T8.7-20", "SKIPPED", "Harvests screen (clicking, the zero-kilogram confirmation, live yield preview)",
               "the screen's source file was not in the files supplied for this stage; verified at repository level only")
    finally:
        db.discard_everything()
        out("")
        out("All test rows were rolled back; the database was left unchanged.")
    return finish()


if __name__ == "__main__":
    sys.exit(main())
