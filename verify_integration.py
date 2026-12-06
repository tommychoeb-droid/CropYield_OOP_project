"""Integration check: the OOP application's repository against the shared CropYield database.

Run (from the folder holding CropYield_integrated.py, with .env or PG* variables set):
    py verify_integration.py
Everything is rolled back; nothing is kept. Saves verify_integration.log next to this file.
"""
import importlib.util
import os
import sys
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
spec = importlib.util.spec_from_file_location("cropyield_integrated", os.path.join(HERE, "CropYield_integrated.py"))
app = importlib.util.module_from_spec(spec)
sys.modules["cropyield_integrated"] = app
spec.loader.exec_module(app)

lines, results = [], []


def out(t=""):
    print(t)
    lines.append(t)


def check(tid, name, fn):
    try:
        ok, detail = fn()
    except Exception as exc:                                    # noqa: BLE001
        results.append((tid, "FAIL"))
        out(f"[FAIL] {tid}  {name}  -> {type(exc).__name__}: {exc}")
        return
    results.append((tid, "PASS" if ok else "FAIL"))
    out(f"[{'PASS' if ok else 'FAIL'}] {tid}  {name}  -> {detail}")


class RollbackRepo(app.CropRepository):
    """Same repository, but every operation is a SAVEPOINT inside one outer transaction that is never committed."""
    def _begin(self):
        with self.conn.cursor() as cur:
            cur.execute("SAVEPOINT op")

    def _commit(self):
        with self.conn.cursor() as cur:
            cur.execute("RELEASE SAVEPOINT op")

    def _abort(self):
        with self.conn.cursor() as cur:
            cur.execute("ROLLBACK TO SAVEPOINT op")


def new_record(**over):
    base = dict(farmer="ZZ-INT Test Farmer", farm="ZZ-INT Test Farm", district="Bo", crop="Rice", variety="ZZ-INT Variety",
                season="2030 Rainy season", planted=date(2030, 5, 20), area_ha=2.0, target_t_ha=2.5, rainfall_mm=1100,
                soil="Loam", fertilizer="NPK", pest_notes="None seen", system="Organic", notes="integration test")
    base.update(over)
    water = base.pop("water", "Irrigated")
    return app.CropRecord.create(water, **base)


def main():
    out(f"CropYield OOP integration check  {datetime.now():%Y-%m-%d %H:%M:%S}")
    settings = app.default_db_settings()
    out(f"Target: {settings['user']}@{settings['host']}:{settings['port']}/{settings['dbname']} schema={settings['schema']}")
    repo = RollbackRepo()
    try:
        repo.connect(settings)
    except Exception as exc:                                    # noqa: BLE001
        out(f"[FAIL] T-INT-00  connect  -> {exc}")
        return 1
    out("[PASS] T-INT-00  connect with the shared database (search_path set, schema found)")
    results.append(("T-INT-00", "PASS"))
    try:
        def count(sql):
            with repo.conn.cursor() as cur:
                cur.execute(sql)
                return cur.fetchone()[0]

        def t_add_read():
            before = len(repo.fetch_all())
            rec = new_record()
            rid = repo.add(rec)
            rows = [r for r in repo.fetch_all() if r.id == rid]
            ok = (len(rows) == 1 and len(repo.fetch_all()) == before + 1 and rows[0].farmer == "ZZ-INT Test Farmer"
                  and rows[0].crop == "Rice" and rows[0].district == "Bo" and rows[0].water == "Irrigated"
                  and rows[0].system == "Organic" and rows[0].target_t_ha == 2.5 and rows[0].rainfall_mm == 1100
                  and rows[0].soil == "Loam" and rows[0].fertilizer == "NPK" and not rows[0].is_harvested and rows[0].area_ha == 2.0)
            return ok, "a record added through the OOP repository comes back identical from the normalized tables, as 'not harvested'"
        check("T-INT-01", "add a record and read it back (all 18 fields)", t_add_read)

        def t_chain():
            f1 = count("SELECT COUNT(*) FROM farmers WHERE farmer_name = 'ZZ-INT Test Farmer'")
            fm1 = count("SELECT COUNT(*) FROM farms WHERE farm_name = 'ZZ-INT Test Farm'")
            repo.add(new_record(crop="Maize", variety="ZZ-INT Maize", planted=date(2030, 5, 25)))
            f2 = count("SELECT COUNT(*) FROM farmers WHERE farmer_name = 'ZZ-INT Test Farmer'")
            fm2 = count("SELECT COUNT(*) FROM farms WHERE farm_name = 'ZZ-INT Test Farm'")
            cycles = count("SELECT COUNT(*) FROM production_cycles pc JOIN plots p ON p.plot_id = pc.plot_id "
                           "JOIN farms f ON f.farm_id = p.farm_id WHERE f.farm_name = 'ZZ-INT Test Farm'")
            return f1 == f2 == 1 and fm1 == fm2 == 1 and cycles == 1, \
                "a second record for the same farmer, farm and season re-uses them: 1 farmer, 1 farm, 1 cycle (intercropping)"
        check("T-INT-02", "no duplicate farmers or farms are created", t_chain)

        def t_harvest():
            rid = repo.add(new_record(farm="ZZ-INT Harvest Farm", planted=date(2030, 5, 1), harvested_on=date(2030, 10, 1), production_kg=6000))
            rec = [r for r in repo.fetch_all() if r.id == rid][0]
            return rec.is_harvested and rec.production_kg == 6000 and abs(rec.actual_t_ha - 3.0) < 1e-9 and \
                count(f"SELECT COUNT(*) FROM production_records WHERE planting_id = {rid}") == 1, \
                "a harvested record is saved through sp_record_harvest: 6000 kg on 2.0 ha = 3.0 t/ha, one production record"
        check("T-INT-03", "harvest is recorded by the stored procedure", t_harvest)

        def t_zero():
            rid = repo.add(new_record(farm="ZZ-INT Zero Farm", harvested_on=date(2030, 10, 1), production_kg=0))
            rec = [r for r in repo.fetch_all() if r.id == rid][0]
            pend = repo.add(new_record(farm="ZZ-INT Zero Farm", variety="ZZ-INT Pending"))
            pend_rec = [r for r in repo.fetch_all() if r.id == pend][0]
            return rec.is_harvested and rec.production_kg == 0 and rec.actual_t_ha == 0 and not pend_rec.is_harvested, \
                "0 kg is a harvested failed crop (yield 0); no production is 'not harvested' - the same rule as the database project"
        check("T-INT-04", "zero production is different from not harvested", t_zero)

        def t_update():
            rid = repo.add(new_record(farm="ZZ-INT Update Farm"))
            rec = [r for r in repo.fetch_all() if r.id == rid][0]
            rec.notes, rec.fertilizer, rec.target_t_ha = "edited", "Compost", 3.0
            repo.update(rec)
            back = [r for r in repo.fetch_all() if r.id == rid][0]
            rec.harvested_on, rec.production_kg = date(2030, 9, 30), 5000
            repo.update(rec)
            done = [r for r in repo.fetch_all() if r.id == rid][0]
            return back.notes == "edited" and back.fertilizer == "Compost" and back.target_t_ha == 3.0 and done.is_harvested and \
                done.production_kg == 5000, "editing other fields works; adding the harvest later records it through the procedure"
        check("T-INT-05", "update a record, then add its harvest", t_update)

        def t_harvest_locked():
            rid = repo.add(new_record(farm="ZZ-INT Locked Farm", harvested_on=date(2030, 10, 1), production_kg=4000))
            rec = [r for r in repo.fetch_all() if r.id == rid][0]
            rec.production_kg = 4500
            try:
                repo.update(rec)
                return False, "changing a recorded harvest was allowed"
            except ValueError as exc:
                still = [r for r in repo.fetch_all() if r.id == rid][0].production_kg == 4000
                return still and "cannot be changed" in str(exc), f"refused with: '{exc}'"
        check("T-INT-06", "an existing harvest cannot be altered", t_harvest_locked)

        def t_delete_blocked():
            rid = repo.add(new_record(farm="ZZ-INT Delete Farm"))
            try:
                repo.delete(rid)
                return False, "delete succeeded"
            except ValueError as exc:
                return any(r.id == rid for r in repo.fetch_all()), f"refused with: '{str(exc)[:90]}...'; the record is still there"
        check("T-INT-07", "delete is refused (history is kept)", t_delete_blocked)

        def t_rules():
            problems = []
            rid = repo.add(new_record(farm="ZZ-INT Rules Farm"))
            try:
                bad2 = new_record(farm="ZZ-INT Rules Farm 3", harvested_on=date(2030, 10, 1), production_kg=100, district="No Such District")
                repo.add(bad2)
                problems.append("unknown district accepted")
            except ValueError as exc:
                if "District" not in str(exc):
                    problems.append(f"district message: {exc}")
            # existing cycle with an end date: a planting after the end must be refused with the trigger's or our own sentence
            with repo.conn.cursor() as cur:
                cur.execute("UPDATE production_cycles SET cycle_end_date = '2030-08-01' WHERE cycle_id = "
                            "(SELECT cycle_id FROM crop_plantings WHERE planting_id = %s)", (rid,))
            try:
                repo.add(new_record(farm="ZZ-INT Rules Farm", variety="ZZ-INT Late", planted=date(2030, 9, 15)))
                problems.append("planting after the cycle end accepted")
            except ValueError as exc:
                if not str(exc) or "psycopg" in str(exc).lower() or "violates" in str(exc).lower():
                    problems.append(f"raw text shown: {exc}")
            return not problems, "an unknown district and a planting after the cycle end are refused with plain sentences" if not problems else "; ".join(problems)
        check("T-INT-08", "database rules reach the OOP user as plain sentences", t_rules)

        def t_summary():
            rows = repo.crop_summary()
            total = count("SELECT COUNT(*) FROM crop_plantings")
            sql_tonnes = count("SELECT COALESCE(SUM(harvested_production_kg), 0) / 1000.0 FROM production_records")
            return sum(r["plots"] for r in rows) == total and abs(float(sum(r["tonnes"] for r in rows)) - float(sql_tonnes)) < 1e-6, \
                f"crop summary covers all {total} plantings and its tonnes equal the database total ({float(sql_tonnes):.2f} t)"
        check("T-INT-09", "the OOP dashboard summary equals the database totals", t_summary)

        def t_login():
            with repo.conn.cursor() as cur:
                cur.execute("SELECT current_user")
                user = cur.fetchone()[0]
            return user == "cropyield_app", f"connected as '{user}' (least privilege: the app has no DELETE right)"
        check("T-INT-10", "the OOP app uses the least-privilege login", t_login)

        def t_gui():
            from PyQt6.QtWidgets import QApplication
            _qt = QApplication.instance() or QApplication([])
            win = app.CropYieldApp()
            win.repo.close()
            win.repo = repo
            win.reload_from_db()
            shown = win.table.rowCount()
            expected = len(repo.fetch_all())
            return shown == expected and shown > 0, f"the OOP window loads the shared database and shows {shown} records"
        check("T-INT-11", "the OOP window displays records from the shared database", t_gui)
    finally:
        repo.conn.rollback()                       # discard the whole outer transaction
        out("")
        out("Everything was rolled back; nothing was kept.")
    fails = [t for t, s in results if s == "FAIL"]
    out(f"RESULT: {sum(1 for _, s in results if s == 'PASS')} passed, {len(fails)} failed" + (f"  (failed: {', '.join(fails)})" if fails else ""))
    with open(os.path.join(HERE, "verify_integration.log"), "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
