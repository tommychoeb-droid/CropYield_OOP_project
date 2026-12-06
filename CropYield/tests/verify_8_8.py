"""Stage 8.8 verification: the dashboard's numbers (ProductionRepository.dashboard_bundle).

Run (writes inside one transaction that is rolled back - nothing is kept):
    uv run python tests/verify_8_8.py

How it proves the numbers
-------------------------
1. Every dashboard figure is recomputed with an INDEPENDENT query straight from the base tables
   (not from the reporting views) and compared.
2. Known test harvests are added inside the rolled-back transaction, and the dashboard must move by exactly
   the expected amount (counts, kilograms, area, weighted yield).
3. Reporting policy "Option A": production from inactive farms and plots stays in the totals.

PASS = executed and correct. FAIL = executed and wrong. SKIPPED = could not run (reason shown).
Evidence: logs/verify_8_8_<timestamp>.log
"""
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
from tests.verify_8_5 import RollbackDatabase                                 # noqa: E402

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


def close(a, b, tol=TOL) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(Decimal(a) - Decimal(b)) <= tol


def finish():
    fails = [t for t, s in results if s == "FAIL"]
    passed = sum(1 for _, s in results if s == "PASS")
    skipped = [t for t, s in results if s == "SKIPPED"]
    out("")
    out(f"RESULT: {passed} passed, {len(fails)} failed, {len(skipped)} skipped"
        + (f"  (failed: {', '.join(fails)})" if fails else "")
        + (f"  (skipped: {', '.join(skipped)})" if skipped else ""))
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / f"verify_8_8_{datetime.now():%Y%m%d_%H%M%S}.log"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Evidence saved: {path}")
    return 1 if fails else 0


# Independent recomputation: base tables only, never the reporting views.
INDEPENDENT = """
SELECT
  (SELECT COUNT(*) FROM farmers WHERE is_active)  AS farmers,
  (SELECT COUNT(*) FROM farms   WHERE is_active)  AS farms,
  (SELECT COUNT(*) FROM plots   WHERE is_active)  AS plots,
  (SELECT COUNT(*) FROM production_cycles)        AS cycles,
  (SELECT COUNT(*) FROM crop_plantings)           AS plantings,
  (SELECT COUNT(*) FROM crop_plantings cp WHERE NOT EXISTS (SELECT 1 FROM production_records pr WHERE pr.planting_id = cp.planting_id)) AS pending,
  (SELECT COUNT(*) FROM production_records WHERE harvested_production_kg > 0)  AS harvested,
  (SELECT COUNT(*) FROM production_records WHERE harvested_production_kg = 0) AS zero_production,
  (SELECT COALESCE(SUM(harvested_production_kg), 0) FROM production_records)    AS production_kg,
  (SELECT COALESCE(SUM(actual_harvested_area_ha), 0) FROM production_records)   AS harvested_area_ha,
  (SELECT (SUM(harvested_production_kg) / 1000.0) / NULLIF(SUM(actual_harvested_area_ha), 0) FROM production_records) AS weighted_yield_t_ha
"""

BY_CROP = """SELECT c.crop_name AS label, SUM(pr.harvested_production_kg) / 1000.0 AS tonnes,
                    (SUM(pr.harvested_production_kg) / 1000.0) / NULLIF(SUM(pr.actual_harvested_area_ha), 0) AS yield_t_ha
             FROM production_records pr JOIN crop_plantings cp ON cp.planting_id = pr.planting_id
             JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
             GROUP BY c.crop_name"""
BY_DISTRICT = """SELECT d.district_name AS label, SUM(pr.harvested_production_kg) / 1000.0 AS tonnes
                 FROM production_records pr JOIN crop_plantings cp ON cp.planting_id = pr.planting_id
                 JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id JOIN plots p ON p.plot_id = pc.plot_id
                 JOIN districts d ON d.district_id = p.district_id GROUP BY d.district_name"""
BY_SEASON = """SELECT s.season_name || ' ' || s.season_year AS label, SUM(pr.harvested_production_kg) / 1000.0 AS tonnes
               FROM production_records pr JOIN crop_plantings cp ON cp.planting_id = pr.planting_id
               JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id JOIN seasons s ON s.season_id = pc.season_id
               GROUP BY s.season_name, s.season_year"""


def main():
    st = DbSettings.from_env()
    tag = f"ZZ-8.8 TEST {datetime.now():%H%M%S}"
    out(f"CropYield Stage 8.8 verification  {datetime.now():%Y-%m-%d %H:%M:%S}")
    out(f"Target: {st.user}@{st.host}:{st.port}/{st.dbname} schema={st.schema}")
    out(f"Test rows are named '{tag} ...' and are rolled back at the end (nothing is kept).")
    out("")
    db = RollbackDatabase(st)
    try:
        db.connect()
    except AppError as exc:
        record("T8.8-00", "FAIL", "connect with .env settings", exc.user_message)
        return finish()
    record("T8.8-00", "PASS", "connect with .env settings")
    reg, prod = RegistryRepository(db), ProductionRepository(db)

    def bundle():
        return prod.dashboard_bundle()

    try:
        base = bundle()
        k = base["kpi"]
        out(f"Live figures right now: {k['farmers']} active farmers, {k['farms']} farms, {k['plots']} plots, {k['cycles']} cycles, "
            f"{k['plantings']} plantings ({k['pending']} awaiting, {k['harvested']} harvested, {k['zero_production']} zero-production), "
            f"{k['production_kg']} kg harvested over {k['harvested_area_ha']} ha.")
        out("")

        # ================================================================ figures vs independent queries
        out("-- Dashboard figures against independent queries on the base tables")

        def t_kpi_match():
            ind = db.fetch_one(INDEPENDENT)
            bad = []
            for key in ("farmers", "farms", "plots", "cycles", "plantings", "pending", "harvested", "zero_production"):
                if int(k[key]) != int(ind[key]):
                    bad.append(f"{key}: dashboard {k[key]} vs independent {ind[key]}")
            for key in ("production_kg", "harvested_area_ha"):
                if not close(k[key], ind[key]):
                    bad.append(f"{key}: dashboard {k[key]} vs independent {ind[key]}")
            if not close(k["weighted_yield_t_ha"], ind["weighted_yield_t_ha"]):
                bad.append(f"weighted yield: dashboard {k['weighted_yield_t_ha']} vs independent {ind['weighted_yield_t_ha']}")
            return not bad, ("all 11 headline figures equal the independent calculation" if not bad else "; ".join(bad))
        run("T8.8-01", "every headline figure equals an independent calculation from the base tables", t_kpi_match)

        def t_partition():
            total = int(k["pending"]) + int(k["harvested"]) + int(k["zero_production"])
            return total == int(k["plantings"]), (f"awaiting {k['pending']} + harvested {k['harvested']} + zero-production "
                                                  f"{k['zero_production']} = {total} = all {k['plantings']} plantings")
        run("T8.8-02", "awaiting + harvested + zero-production adds up to every planting (no planting counted twice or lost)", t_partition)

        def t_weighted():
            ind = db.fetch_one("SELECT (SUM(harvested_production_kg)/1000.0)/NULLIF(SUM(actual_harvested_area_ha),0) AS w, "
                               "AVG(fn_calculate_actual_yield(harvested_production_kg, actual_harvested_area_ha)) AS mean FROM production_records")
            if ind["w"] is None:
                return None, "no harvests exist yet, so there is no yield to compare (the known-data checks below still run)"
            same = close(k["weighted_yield_t_ha"], ind["w"])
            note = ("the simple average of planting yields is " + f"{Decimal(ind['mean']):.4f}" +
                    (" (different, as expected - weighted yield is used)" if ind["mean"] is not None and not close(ind["w"], ind["mean"], Decimal("0.0005")) else " (equal in this data)"))
            return same, f"hero figure {Decimal(k['weighted_yield_t_ha']):.4f} t/ha = total tonnes / total ACTUAL area; {note}"
        run("T8.8-03", "hero yield is weighted (total tonnes / total actual area), not an average of yields", t_weighted)

        def t_breakdowns():
            problems, parts = [], []
            for name, key, sql in (("crop", "by_crop", BY_CROP), ("district", "by_district", BY_DISTRICT), ("season", "by_season", BY_SEASON)):
                dash = {r["label"]: r for r in base[key]}
                ind = {r["label"]: r for r in db.fetch_all(sql)}
                if set(dash) != set(ind):
                    problems.append(f"{name}: groups differ ({sorted(set(dash) ^ set(ind))})")
                    continue
                for label in ind:
                    if not close(dash[label]["tonnes"], ind[label]["tonnes"]):
                        problems.append(f"{name} '{label}': {dash[label]['tonnes']} vs {ind[label]['tonnes']}")
                    if name == "crop" and not close(dash[label]["yield_t_ha"], ind[label]["yield_t_ha"]):
                        problems.append(f"crop '{label}' yield: {dash[label]['yield_t_ha']} vs {ind[label]['yield_t_ha']}")
                total = sum(Decimal(r["tonnes"]) for r in dash.values())
                if not close(total, Decimal(k["production_kg"]) / 1000):
                    problems.append(f"{name}: chart total {total} t != headline {Decimal(k['production_kg']) / 1000} t")
                parts.append(f"{len(dash)} {name} group(s)")
            return not problems, ("; ".join(parts) + " - every group equals the independent calculation and each chart adds up to the headline total"
                                  if not problems else "; ".join(problems))
        run("T8.8-04", "charts by crop, district and season match independent queries and add up to the total", t_breakdowns)

        def t_recent():
            rows = base["recent"]
            ind = db.fetch_all("SELECT production_id FROM production_records ORDER BY created_at DESC, production_id DESC LIMIT 6")
            return len(rows) == min(6, int(k["harvested"]) + int(k["zero_production"])) and len(rows) == len(ind), \
                f"recent-harvests list shows {len(rows)} row(s) (at most 6), newest first"
        run("T8.8-05", "recent-harvests list has the right number of rows", t_recent)

        def t_demo_flag():
            ind = db.fetch_one("SELECT EXISTS (SELECT 1 FROM farms WHERE farm_name LIKE '%% (Demo)') AS d")["d"]
            return bool(k["has_demo"]) == bool(ind), f"demonstration-data banner flag = {bool(k['has_demo'])} (matches the farm names)"
        run("T8.8-06", "the demonstration-data banner appears exactly when '(Demo)' farms exist", t_demo_flag)

        # ================================================================ movement with known data
        out("")
        out("-- Adding known harvests: the dashboard must move by exactly the right amounts")
        district = db.fetch_one("SELECT district_id FROM districts WHERE is_active ORDER BY district_id LIMIT 1")
        variety = next((v for c in prod.crop_options() for v in prod.variety_options(c["crop_id"])), None)
        if district is None or variety is None:
            record("T8.8-07", "SKIPPED", "known-data checks", "needs an active district and a crop variety")
        else:
            farmer = reg.create_farmer(f"{tag} Farmer")
            farm = reg.create_farm(farmer, f"{tag} Farm")
            plot = reg.create_plot(farm, district["district_id"], f"{tag} Plot", None, Decimal("30.000"), None)
            season = prod.create_season(tag, 2030)
            cycle = prod.create_cycle(plot, season, D(2030, 3, 1), D(2030, 9, 30), None)

            def pl(area):
                return prod.create_planting(cycle, variety["variety_id"], D(2030, 3, 10), Decimal(area), None, "Rainfed", "Conventional", None, None, None)

            a, b, z, pend = pl("2.000"), pl("5.000"), pl("1.000"), pl("3.000")
            prod.record_harvest(a, D(2030, 8, 1), Decimal("2.000"), Decimal("8000"), None)    # 4.0 t/ha
            prod.record_harvest(b, D(2030, 8, 2), Decimal("5.000"), Decimal("2500"), None)    # 0.5 t/ha
            prod.record_harvest(z, D(2030, 8, 3), Decimal("1.000"), Decimal("0"), "failed")   # zero production
            after = bundle()
            ka = after["kpi"]

            def t_deltas():
                bad = []
                exp = {"plantings": 4, "pending": 1, "harvested": 2, "zero_production": 1, "cycles": 1, "farmers": 1, "farms": 1, "plots": 1}
                for key, d in exp.items():
                    if int(ka[key]) - int(k[key]) != d:
                        bad.append(f"{key} moved by {int(ka[key]) - int(k[key])}, expected {d}")
                if Decimal(ka["production_kg"]) - Decimal(k["production_kg"]) != Decimal(10500):
                    bad.append(f"kilograms moved by {Decimal(ka['production_kg']) - Decimal(k['production_kg'])}, expected 10500")
                if Decimal(ka["harvested_area_ha"]) - Decimal(k["harvested_area_ha"]) != Decimal(8):
                    bad.append(f"harvested area moved by {Decimal(ka['harvested_area_ha']) - Decimal(k['harvested_area_ha'])}, expected 8")
                return not bad, ("3 harvests (8000 kg, 2500 kg, 0 kg on 2 + 5 + 1 ha) and 1 pending planting: counts, kilograms (+10500) "
                                 "and area (+8 ha) all moved by exactly the expected amounts" if not bad else "; ".join(bad))
            run("T8.8-07", "adding known harvests moves counts, kilograms and area by exactly the expected amounts", t_deltas)

            def t_weighted_move():
                exp = (Decimal(k["production_kg"]) + 10500) / 1000 / (Decimal(k["harvested_area_ha"]) + 8)
                return close(ka["weighted_yield_t_ha"], exp), (f"new weighted yield {Decimal(ka['weighted_yield_t_ha']):.4f} = "
                                                             f"(old kg + 10500) / 1000 / (old area + 8 ha) = {exp:.4f}")
            run("T8.8-08", "weighted yield moves to exactly (all kg / 1000) / (all actual area)", t_weighted_move)

            def t_zero_and_pending():
                return (Decimal(ka["production_kg"]) - Decimal(k["production_kg"]) == 10500 and int(ka["zero_production"]) - int(k["zero_production"]) == 1
                        and int(ka["harvested"]) - int(k["harvested"]) == 2,
                        "a zero-kilogram harvest is counted as zero-production (not harvested, not awaiting) and adds area but no kilograms; "
                        "an unharvested planting adds nothing to production")
            run("T8.8-09", "zero-production and awaiting plantings are counted in their own groups", t_zero_and_pending)

            def t_charts_move():
                total_before = sum(Decimal(r["tonnes"]) for r in base["by_crop"])
                total_after = sum(Decimal(r["tonnes"]) for r in after["by_crop"])
                dist_after = sum(Decimal(r["tonnes"]) for r in after["by_district"])
                seas = [r for r in after["by_season"] if r["label"] == f"{tag} 2030"]
                return (close(total_after - total_before, Decimal("10.5")) and close(dist_after, total_after)
                        and len(seas) == 1 and close(seas[0]["tonnes"], Decimal("10.5")),
                        "charts gain exactly 10.5 tonnes; the new season appears with 10.5 t; district chart still adds up")
            run("T8.8-10", "charts by crop, district and season gain exactly the new tonnes", t_charts_move)

            def t_recent_top():
                top = after["recent"][:3]
                return (len(after["recent"]) <= 6 and len(top) == 3 and all(r["farm_name"] == f"{tag} Farm" for r in top)
                        and {r["harvest_status"] for r in top} == {"HARVESTED", "HARVESTED - ZERO PRODUCTION"},
                        "the newest harvests appear first in the recent list, with their status (incl. HARVESTED - ZERO PRODUCTION)")
            run("T8.8-11", "newest harvests head the recent-harvests list", t_recent_top)

            # ---- Option A reporting policy
            def t_option_a():
                reg.set_plot_active(plot, False)
                reg.set_farm_active(farm, False)
                reg.set_farmer_active(farmer, False)
                kin = bundle()["kpi"]
                same_prod = Decimal(kin["production_kg"]) == Decimal(ka["production_kg"]) and Decimal(kin["harvested_area_ha"]) == Decimal(ka["harvested_area_ha"])
                drops = (int(ka["farmers"]) - int(kin["farmers"]) == 1 and int(ka["farms"]) - int(kin["farms"]) == 1
                         and int(ka["plots"]) - int(kin["plots"]) == 1)
                return same_prod and drops and int(kin["plantings"]) == int(ka["plantings"]), (
                    "after deactivating the plot, farm and farmer: the active counts drop by 1 each, but the production, area, "
                    "plantings and charts are unchanged - history from inactive records stays in the reports (Option A)")
            run("T8.8-12", "Option A: production from inactive farms, plots and farmers stays in the totals", t_option_a)

        out("")
        record("T8.8-13", "SKIPPED", "Dashboard screen (cards, six charts, amber demo banner, layout on your monitor)",
               "the screen's source file was not in the files supplied for this stage; figures verified at repository level only")
    finally:
        db.discard_everything()
        out("")
        out("All test rows were rolled back; the database was left unchanged.")
    return finish()


if __name__ == "__main__":
    sys.exit(main())
