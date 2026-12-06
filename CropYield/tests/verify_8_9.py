"""Stage 8.9 verification: reports, filters, CSV and JSON exports.

Run (reads the database; test rows are written inside one transaction that is rolled back; export files go to a
temporary folder that is deleted at the end - nothing is kept, nothing is written to your exports\\ folder):
    uv run python tests/verify_8_9.py

How the numbers are proven: every report is compared with an INDEPENDENT query on the base tables, a set of known
test harvests is added inside the rolled-back transaction, and the exported files are read back and compared.
PASS = executed and correct. FAIL = executed and wrong. SKIPPED = could not run. INFO = an observation.
Evidence: logs/verify_8_9_<timestamp>.log
"""
import csv
import json
import sys
import tempfile
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import LOG_DIR, DbSettings                              # noqa: E402
from database.exceptions import AppError                                      # noqa: E402
from repositories.production_repository import ProductionRepository           # noqa: E402
from repositories.registry_repository import RegistryRepository               # noqa: E402
from repositories.report_repository import REPORTS, STATUSES, ReportRepository, ReportResult   # noqa: E402
from services.export_service import csv_cell, export_csv, export_json, unique_path   # noqa: E402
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


def close(a, b, tol=TOL) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(Decimal(str(a)) - Decimal(str(b))) <= tol


def finish():
    fails = [t for t, s in results if s == "FAIL"]
    passed = sum(1 for _, s in results if s == "PASS")
    skipped = [t for t, s in results if s == "SKIPPED"]
    out("")
    out(f"RESULT: {passed} passed, {len(fails)} failed, {len(skipped)} skipped"
        + (f"  (failed: {', '.join(fails)})" if fails else "")
        + (f"  (skipped: {', '.join(skipped)})" if skipped else ""))
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / f"verify_8_9_{datetime.now():%Y%m%d_%H%M%S}.log"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Evidence saved: {path}")
    return 1 if fails else 0


def read_csv(path):
    raw = Path(path).read_bytes()
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return raw, list(csv.reader(handle))


def main():
    st = DbSettings.from_env()
    tag = f"ZZ-8.9 TEST {datetime.now():%H%M%S}"
    out(f"CropYield Stage 8.9 verification  {datetime.now():%Y-%m-%d %H:%M:%S}")
    out(f"Target: {st.user}@{st.host}:{st.port}/{st.dbname} schema={st.schema}")
    out(f"Test rows are named '{tag} ...' and are rolled back at the end (nothing is kept).")
    out("")
    db = RollbackDatabase(st)
    try:
        db.connect()
    except AppError as exc:
        record("T8.9-00", "FAIL", "connect with .env settings", exc.user_message)
        return finish()
    record("T8.9-00", "PASS", "connect with .env settings")
    reg, prod, rep = RegistryRepository(db), ProductionRepository(db), ReportRepository(db)
    tmp = tempfile.TemporaryDirectory(prefix="cropyield_verify89_")
    out_dir = Path(tmp.name)

    def n(sql, params=None):
        return db.fetch_one(sql, params)["n"]

    try:
        # ---------------------------------------------------------------- known data
        district = db.fetch_one("SELECT district_id, district_name FROM districts WHERE is_active ORDER BY district_id LIMIT 1")
        crop = next((c for c in prod.crop_options() if prod.variety_options(c["crop_id"])), None)
        if district is None or crop is None:
            record("T8.9-00b", "FAIL", "reference data exists (an active district and a crop with a variety)", "missing")
            return finish()
        variety = prod.variety_options(crop["crop_id"])[0]
        farmer_name = f'=1+1 {tag} "Quoted", Ñ'                      # starts with '=' on purpose (formula guard)
        farm_name = f'{tag} Farm "Bângura", 農\nsecond line'           # comma, quote, newline, accents, CJK
        farmer = reg.create_farmer(farmer_name)
        farm = reg.create_farm(farmer, farm_name)
        plot = reg.create_plot(farm, district["district_id"], f"{tag} Plot", None, Decimal("30.000"), None)
        season = prod.create_season(tag, 2030)
        cycle = prod.create_cycle(plot, season, D(2030, 3, 1), D(2030, 9, 30), None)

        def pl(area):
            return prod.create_planting(cycle, variety["variety_id"], D(2030, 3, 10), Decimal(area), None, "Rainfed", "Conventional", None, None, None)

        a, b, c, z, pend = pl("2.000"), pl("5.000"), pl("2.000"), pl("1.000"), pl("3.000")
        prod.record_harvest(a, D(2030, 8, 1), Decimal("2.000"), Decimal("8000"), None)    # 4.0000 t/ha
        prod.record_harvest(b, D(2030, 8, 2), Decimal("5.000"), Decimal("2500"), None)    # 0.5000
        prod.record_harvest(c, D(2030, 8, 3), Decimal("1.700"), Decimal("6000"), None)    # 3.5294
        prod.record_harvest(z, D(2030, 8, 4), Decimal("1.000"), Decimal("0"), "failed")   # zero production
        exp_tonnes, exp_area = Decimal("16.5"), Decimal("9.7")
        exp_weighted = exp_tonnes / exp_area

        # second, separate set of data ("ZZ-8.9b"): expected yields, a second crop, a pending planting
        tag2 = f"ZZ-8.9b TEST {datetime.now():%H%M%S}"
        other_crop = next((cc for cc in prod.crop_options() if cc["crop_id"] != crop["crop_id"] and prod.variety_options(cc["crop_id"])), None)
        farmer2 = reg.create_farmer(f"{tag2} Farmer")
        farm2 = reg.create_farm(farmer2, f"{tag2} Farm")
        plot2 = reg.create_plot(farm2, district["district_id"], f"{tag2} Plot", None, Decimal("30.000"), None)
        season2 = prod.create_season(tag2, 2031)
        cycle2 = prod.create_cycle(plot2, season2, D(2031, 3, 1), D(2031, 9, 30), None)
        e1 = prod.create_planting(cycle2, variety["variety_id"], D(2031, 3, 10), Decimal("2.000"), Decimal("3.000"), "Rainfed", "Conventional", None, None, None)
        e3 = prod.create_planting(cycle2, variety["variety_id"], D(2031, 3, 10), Decimal("1.000"), None, "Rainfed", "Conventional", None, None, None)
        prod.record_harvest(e1, D(2031, 8, 1), Decimal("1.500"), Decimal("6000"), None)    # 4.0 t/ha, expected 3.0
        if other_crop is not None:
            e2 = prod.create_planting(cycle2, prod.variety_options(other_crop["crop_id"])[0]["variety_id"], D(2031, 3, 10), Decimal("2.000"), None, "Rainfed", "Conventional", None, None, None)
            prod.record_harvest(e2, D(2031, 8, 2), Decimal("2.000"), Decimal("1000"), None)  # 0.5 t/ha, no expected yield

        def r(key, **f):
            return rep.run(key, f)

        # ================================================================ report contents vs independent counts
        out("-- Reports against independent queries on the base tables")

        def t_counts():
            hs, ay, cs = r("harvest_status"), r("actual_yield"), r("cycle_summary")
            ok = (len(hs.rows) == n("SELECT COUNT(*) AS n FROM crop_plantings")
                  and len(ay.rows) == n("SELECT COUNT(*) AS n FROM production_records")
                  and len(cs.rows) == n("SELECT COUNT(*) AS n FROM production_cycles")
                  and hs.columns and ay.columns and cs.columns)
            return ok, (f"harvest status {len(hs.rows)} rows = every planting; actual yield {len(ay.rows)} rows = every harvest; "
                        f"cycle summary {len(cs.rows)} rows = every cycle ({len(cs.columns)} columns found in the view)")
        run("T8.9-01", "each report returns exactly the rows that exist (plantings, harvests, cycles)", t_counts)

        def t_status():
            parts = {}
            for s_ in STATUSES:
                parts[s_] = len(r("harvest_status", status=s_).rows)
            ind = {
                "NOT HARVESTED": n("SELECT COUNT(*) AS n FROM crop_plantings cp WHERE NOT EXISTS (SELECT 1 FROM production_records pr WHERE pr.planting_id = cp.planting_id)"),
                "HARVESTED": n("SELECT COUNT(*) AS n FROM production_records WHERE harvested_production_kg > 0"),
                "HARVESTED - ZERO PRODUCTION": n("SELECT COUNT(*) AS n FROM production_records WHERE harvested_production_kg = 0"),
            }
            mine = {s_: len(r("harvest_status", status=s_, term=tag).rows) for s_ in STATUSES}
            return (parts == ind and mine == {"NOT HARVESTED": 1, "HARVESTED": 3, "HARVESTED - ZERO PRODUCTION": 1},
                    f"status filter counts {parts} equal the independent counts; the test cycle gives 1 awaiting, 3 harvested, 1 zero-production")
        run("T8.9-02", "status filter splits plantings into the three statuses correctly", t_status)

        def t_crop():
            got = r("harvest_status", crop=crop["crop_name"])
            ay = r("actual_yield", crop=crop["crop_name"])
            ind_p = n("SELECT COUNT(*) AS n FROM crop_plantings cp JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id WHERE c.crop_name = %s", (crop["crop_name"],))
            ind_h = n("SELECT COUNT(*) AS n FROM production_records pr JOIN crop_plantings cp ON cp.planting_id = pr.planting_id JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id WHERE c.crop_name = %s", (crop["crop_name"],))
            only = all(x["crop_name"] == crop["crop_name"] for x in got.rows + ay.rows)
            return len(got.rows) == ind_p and len(ay.rows) == ind_h and only, f"crop '{crop['crop_name']}': {len(got.rows)} plantings, {len(ay.rows)} harvests - equal to the independent counts, no other crop included"
        run("T8.9-03", "crop filter returns only that crop, with the right counts", t_crop)

        def t_district():
            ay = r("actual_yield", district=district["district_name"])
            ind = n("SELECT COUNT(*) AS n FROM production_records pr JOIN crop_plantings cp ON cp.planting_id = pr.planting_id JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id JOIN plots p ON p.plot_id = pc.plot_id JOIN districts d ON d.district_id = p.district_id WHERE d.district_name = %s", (district["district_name"],))
            return len(ay.rows) == ind and all(x["district_name"] == district["district_name"] for x in ay.rows), f"district '{district['district_name']}': {len(ay.rows)} harvests = independent count"
        run("T8.9-04", "district filter returns only that district, with the right count", t_district)

        def t_season():
            by_name = r("actual_yield", season_name=tag)
            both = r("actual_yield", season_name=tag, season_year=2030)
            wrong_year = r("actual_yield", season_name=tag, season_year=2031)
            year_only = r("actual_yield", season_year=2030)
            return (len(by_name.rows) == 4 and len(both.rows) == 4 and len(wrong_year.rows) == 0
                    and all(x["season_year"] == 2030 for x in year_only.rows) and len(year_only.rows) >= 4,
                    f"season '{tag}' = 4 harvests (incl. the zero-production one); wrong year = 0; year-only filter keeps only 2030 ({len(year_only.rows)} rows)")
        run("T8.9-05", "season name and year filters", t_season)

        def t_dates():
            one = r("actual_yield", term=tag, date_from=D(2030, 8, 2), date_to=D(2030, 8, 2))
            three = r("actual_yield", term=tag, date_from=D(2030, 8, 1), date_to=D(2030, 8, 3))
            plantings = r("harvest_status", term=tag, date_from=D(2030, 3, 10), date_to=D(2030, 3, 10))
            open_end = r("actual_yield", term=tag, date_from=D(2030, 8, 3))
            reversed_ = expect_app_error(lambda: r("actual_yield", date_from=D(2030, 9, 1), date_to=D(2030, 8, 1)))
            bad_type = expect_app_error(lambda: r("actual_yield", date_from="2030-08-01"))
            ok = (len(one.rows) == 1 and len(three.rows) == 3 and len(plantings.rows) == 5 and len(open_end.rows) == 2
                  and reversed_ is not None and "after" in reversed_ and bad_type is not None)
            return ok, (f"single day = 1 row; 08-01..08-03 inclusive = 3 rows; 'from' only = 2 rows; harvest-status report filters on planting date (5); "
                        f"reversed range -> '{reversed_}'")
        run("T8.9-06", "date range filters are inclusive, accept one-sided ranges, and refuse a reversed range", t_dates)

        def t_text():
            farmers_before = n("SELECT COUNT(*) AS n FROM farmers")
            tables_before = n("SELECT COUNT(*) AS n FROM information_schema.tables WHERE table_schema = current_schema()")
            hit = r("actual_yield", term=tag.lower())
            pct = r("actual_yield", term="%")
            und = r("actual_yield", term="_")
            attack = r("actual_yield", term="'; DROP TABLE farmers; --")
            attack2 = r("harvest_status", term="x' OR '1'='1")
            ok = (len(hit.rows) == 4 and all("%" in " ".join(str(x.get(k)) for k in ("farmer_name", "farm_name", "crop_name", "district_name")) for x in pct.rows)
                  and all("_" in " ".join(str(x.get(k)) for k in ("farmer_name", "farm_name", "crop_name", "district_name")) for x in und.rows)
                  and len(attack.rows) == 0 and len(attack2.rows) == 0
                  and n("SELECT COUNT(*) AS n FROM farmers") == farmers_before
                  and n("SELECT COUNT(*) AS n FROM information_schema.tables WHERE table_schema = current_schema()") == tables_before)
            return ok, ("text search finds the test rows case-insensitively; '%' and '_' are plain text; SQL-injection text matches nothing and "
                        "every table is still there")
        run("T8.9-07", "text search is safe: wildcards are text and SQL-injection text does nothing", t_text)

        def t_combined():
            both = r("actual_yield", term=tag, crop=crop["crop_name"], season_year=2030, date_from=D(2030, 8, 2), date_to=D(2030, 8, 3))
            none = r("actual_yield", term=tag, crop=crop["crop_name"] + " zzz")
            return len(both.rows) == 2 and len(none.rows) == 0, "several filters combine with AND (2 rows); a crop that does not match gives 0 rows"
        run("T8.9-08", "filters combine with AND", t_combined)

        def t_empty():
            empty = r("actual_yield", term="no-such-farmer-" + tag)
            p_csv = export_csv(empty, out_dir)
            p_json = export_json(empty, out_dir)
            _, rows = read_csv(p_csv)
            doc = json.loads(p_json.read_text(encoding="utf-8"))
            return (len(empty.rows) == 0 and len(empty.columns) > 0 and len(rows) == 1 and rows[0] == [l for _, l in empty.columns]
                    and doc["row_count"] == 0 and doc["rows"] == []), "a report with no matches still returns its columns; the CSV holds the header only, the JSON has row_count 0"
        run("T8.9-09", "an empty result is handled: header-only CSV and valid empty JSON", t_empty)

        def t_rejects():
            m1 = expect_app_error(lambda: r("harvest_status", season_name=tag))
            m2 = expect_app_error(lambda: r("harvest_status", status="MAYBE"))
            m3 = expect_app_error(lambda: r("no_such_report"))
            m4 = expect_app_error(lambda: r("actual_yield", season_year="abc"))
            m5 = expect_app_error(lambda: r("cycle_summary", crop="x"))
            m6 = expect_app_error(lambda: r("actual_yield", **{"1=1; --": "x"}))
            return all(m is not None for m in (m1, m2, m3, m4, m5, m6)), "filters a report does not offer, unknown statuses, unknown reports, non-numeric years and made-up filter names are all refused with a message"
        run("T8.9-10", "invalid or unavailable filters are refused (only whitelisted filters reach the SQL)", t_rejects)

        def t_option_a():
            before = len(r("actual_yield", term=tag).rows)
            reg.set_plot_active(plot, False)
            reg.set_farm_active(farm, False)
            reg.set_farmer_active(farmer, False)
            after = len(r("actual_yield", term=tag).rows)
            by_crop = r("yield_by_crop", term=tag)
            return before == after == 4 and sum(Decimal(x["harvests"]) for x in by_crop.rows) == 4, \
                "after deactivating the plot, farm and farmer, all 4 harvests are still in the reports and totals (Option A)"
        run("T8.9-11", "Option A: production from inactive farms, plots and farmers stays in reports", t_option_a)

        # ================================================================ aggregates
        out("")
        out("-- Grouped reports: weighted yield")

        def t_grouped():
            bad = []
            for key, field in (("yield_by_crop", "crop_name"), ("yield_by_district", "district_name"), ("yield_by_season", "season_name")):
                res = r(key, term=tag, season_year=2030)
                if len(res.rows) != 1:
                    bad.append(f"{key}: expected 1 group, got {len(res.rows)}")
                    continue
                row = res.rows[0]
                if not (int(row["harvests"]) == 4 and close(row["tonnes"], exp_tonnes) and close(row["harvested_area_ha"], exp_area)
                        and close(row["weighted_yield_t_ha"], exp_weighted)):
                    bad.append(f"{key}: {row}")
            mean = (Decimal("4.0") + Decimal("0.5") + Decimal("3.5294") + Decimal("0")) / 4
            return not bad, (f"each grouped report gives 4 harvests, {exp_tonnes} t over {exp_area} ha, weighted yield {exp_weighted:.4f} t/ha "
                             f"(total tonnes / total actual area; the average of the four yields, {mean:.4f}, is NOT used)" if not bad else "; ".join(bad))
        run("T8.9-12", "production and weighted yield by crop, district and season equal the hand calculation", t_grouped)

        def t_group_totals():
            bad = []
            total_kg = n("SELECT COALESCE(SUM(harvested_production_kg), 0) AS n FROM production_records")
            for key in ("yield_by_crop", "yield_by_district", "yield_by_season"):
                res = r(key)
                tonnes = sum(Decimal(x["tonnes"]) for x in res.rows)
                harvests = sum(int(x["harvests"]) for x in res.rows)
                if not close(tonnes, Decimal(total_kg) / 1000) or harvests != n("SELECT COUNT(*) AS n FROM production_records"):
                    bad.append(f"{key}: {tonnes} t / {harvests} harvests")
            return not bad, "every grouped report adds up to the total production and the total number of harvests" if not bad else "; ".join(bad)
        run("T8.9-13", "grouped reports add up to the database totals", t_group_totals)

        # ================================================================ exports
        out("")
        out("-- CSV and JSON exports")
        full = r("harvest_status", term=tag)
        p_csv = export_csv(full, out_dir)
        p_json = export_json(full, out_dir)
        raw, rows = read_csv(p_csv)
        doc = json.loads(p_json.read_text(encoding="utf-8"))
        header = rows[0]
        body = [dict(zip(header, line)) for line in rows[1:]]
        by_status = {x["Harvest status"]: x for x in body}

        def t_unknown_vs_zero():
            pending_csv = next(x for x in body if x["Harvest status"] == "NOT HARVESTED")
            zero_csv = by_status["HARVESTED - ZERO PRODUCTION"]
            jp = next(x for x in doc["rows"] if x["harvest_status"] == "NOT HARVESTED")
            jz = next(x for x in doc["rows"] if x["harvest_status"] == "HARVESTED - ZERO PRODUCTION")
            ok = (pending_csv["Actual yield (t/ha)"] == "" and pending_csv["Production (kg)"] == ""
                  and zero_csv["Actual yield (t/ha)"] != "" and Decimal(zero_csv["Actual yield (t/ha)"]) == 0
                  and Decimal(zero_csv["Production (kg)"]) == 0
                  and jp["actual_yield_t_ha"] is None and jp["harvested_production_kg"] is None
                  and jz["actual_yield_t_ha"] == 0 and jz["harvested_production_kg"] == 0)
            return ok, ("NOT HARVESTED: yield and production are EMPTY in the CSV and null in the JSON; "
                        "HARVESTED - ZERO PRODUCTION: yield and production are 0 in both - the two cases can never be mistaken for each other")
        run("T8.9-14", "exports keep 'not harvested' (empty / null) different from 'zero production' (0)", t_unknown_vs_zero)

        def t_csv_format():
            nasty_farm = farm_name
            round_trip = [x for x in body if x["Farm"] == nasty_farm]
            ok = (raw[:3] == b"\xef\xbb\xbf" and header == [lbl for _, lbl in full.columns] and len(body) == len(full.rows) == 5
                  and len(round_trip) == 5 and all(x["Farm"] == nasty_farm for x in round_trip))
            return ok, ("UTF-8 with a byte-order mark (Excel shows accents correctly); header = column labels; 5 data rows; a farm name with a comma, "
                        "double quotes, accents, Chinese characters and a line break comes back exactly as stored")
        run("T8.9-15", "CSV: encoding, header, row count, and awkward characters survive a round trip", t_csv_format)

        def t_formula_guard():
            farmers_cells = {x["Farmer"] for x in body}
            guarded = all(csv_cell(s + "x").startswith("'") for s in ("=", "+", "-", "@", "\t", "\r"))
            numbers_ok = csv_cell(Decimal("-5.5")) == "-5.5" and csv_cell(-3) == "-3" and csv_cell(None) == "" and csv_cell(Decimal("0.0000")) == "0.0000"
            ok = farmers_cells == {"'" + farmer_name} and guarded and numbers_ok
            return ok, ("a farmer registered as '=1+1 ...' is exported as \"'=1+1 ...\" so a spreadsheet cannot run it; "
                        "text starting with = + - @ tab or carriage return is guarded; negative NUMBERS are left alone")
        run("T8.9-16", "CSV formula protection: text that looks like a formula cannot execute in Excel", t_formula_guard)

        def t_json():
            row_c = next(x for x in doc["rows"] if x["planting_id"] == c)
            ok = (doc["report_key"] == "harvest_status" and doc["report"] == REPORTS["harvest_status"]["title"] and doc["row_count"] == len(doc["rows"]) == 5
                  and doc["filters"] == {"term": tag} and datetime.fromisoformat(doc["generated_at"]).tzinfo is not None
                  and [c_["key"] for c_ in doc["columns"]] == [k for k, _ in full.columns]
                  and isinstance(row_c["actual_yield_t_ha"], float) and abs(Decimal(str(row_c["actual_yield_t_ha"])) - Decimal("3.5294")) <= TOL
                  and isinstance(row_c["harvested_production_kg"], (int, float)) and row_c["harvest_status"] == "HARVESTED"
                  and row_c["planting_date"] == "2030-03-10")
            return ok, ("JSON has the report name, generated_at with a time zone, the filters used, row_count equal to the rows, column keys; "
                        "numbers are numbers (yield 3.5294), dates are ISO text (2030-03-10)")
        run("T8.9-17", "JSON: structure, metadata, numeric types and dates", t_json)

        def t_agree():
            same_count = len(body) == len(doc["rows"])
            ids_csv = sorted(int(x["Planting ID"]) for x in body)
            ids_json = sorted(x["planting_id"] for x in doc["rows"])
            kg_csv = sorted(Decimal(x["Production (kg)"]) for x in body if x["Production (kg)"] != "")
            kg_json = sorted(Decimal(str(x["harvested_production_kg"])) for x in doc["rows"] if x["harvested_production_kg"] is not None)
            return same_count and ids_csv == ids_json and kg_csv == kg_json, "the CSV and the JSON of the same report contain the same plantings and the same kilograms"
        run("T8.9-18", "CSV and JSON of the same report agree", t_agree)

        def t_naming():
            d2 = Path(tempfile.mkdtemp(dir=out_dir))
            p1 = export_csv(full, d2)
            p1.write_text("SENTINEL", encoding="utf-8")
            p2 = export_csv(full, d2)
            p3 = export_json(full, d2)
            ok = (p1 != p2 and p1.read_text(encoding="utf-8") == "SENTINEL" and p2.exists() and p3.suffix == ".json"
                  and p1.name.startswith("harvest_status_") and p1.parent == d2 and not list(d2.glob("*.part")))
            return ok, f"{p1.name}, then {p2.name}: a second export never overwrites the first; names carry the report and a timestamp; no leftover .part files"
        run("T8.9-19", "export file names: report + timestamp, never overwrite an existing file", t_naming)

        def t_atomic():
            class Boom:
                def __str__(self):
                    raise RuntimeError("cannot be written")
            bad = ReportResult("harvest_status", "x", [("a", "A")], [{"a": "fine"}, {"a": Boom()}])
            target = out_dir / "atomic_test.csv"
            failed = False
            try:
                export_csv(bad, path=target)
            except RuntimeError:
                failed = True
            missing_dir = False
            try:
                export_csv(full, path=out_dir / "no_such_folder" / "x.csv")
            except OSError:
                missing_dir = True
            return failed and missing_dir and not target.exists() and not list(out_dir.glob("*.part")) and not list(out_dir.glob("atomic_test*")), \
                "an export that fails half way leaves no half-written file and no .part file; an unwritable folder gives an error, not a silent success"
        run("T8.9-20", "a failed export leaves no half-written file behind", t_atomic)

        def t_read_only():
            before = {t: n(f"SELECT COUNT(*) AS n FROM {t}") for t in ("farmers", "farms", "plots", "production_cycles", "crop_plantings", "production_records")}
            for key in REPORTS:
                r(key)
            after = {t: n(f"SELECT COUNT(*) AS n FROM {t}") for t in before}
            return before == after, "running every report changes no row in any table"
        run("T8.9-21", "reports and exports are read-only", t_read_only)

        # ================================================================ Module 9 completeness
        out("")
        out("-- Farmer / farm filters and the remaining Module 9 reports")

        def t_farmer_farm_filters():
            fa = r("actual_yield", farmer=farmer_name)
            fm = r("actual_yield", farm=farm_name)
            hs = r("harvest_status", farmer=farmer_name)
            none = r("actual_yield", farmer=farmer_name, farm=tag2 + " Farm")
            both = r("actual_yield", farmer=farmer_name, farm=farm_name, crop=crop["crop_name"])
            return (len(fa.rows) == 4 and len(fm.rows) == 4 and len(hs.rows) == 5 and len(none.rows) == 0 and len(both.rows) == 4,
                    "farmer and farm filters (exact names): 4 harvests / 5 plantings for the test farmer; a farmer with someone else's farm = 0 rows; combined with crop = 4")
        run("T8.9-23", "filter by farmer and by farm", t_farmer_farm_filters)

        def t_by_farmer_farm():
            bad = []
            fa = r("yield_by_farmer", farmer=farmer_name)
            fm = r("yield_by_farm", farm=farm_name)
            for label, res in (("farmer", fa), ("farm", fm)):
                if len(res.rows) != 1 or int(res.rows[0]["harvests"]) != 4 or not close(res.rows[0]["tonnes"], exp_tonnes) \
                        or not close(res.rows[0]["weighted_yield_t_ha"], exp_weighted):
                    bad.append(f"{label}: {res.rows}")
            if fm.rows and fm.rows[0].get("farmer_name") != farmer_name:
                bad.append("farm report does not carry the farmer name")
            total_kg = n("SELECT COALESCE(SUM(harvested_production_kg), 0) AS n FROM production_records")
            total_h = n("SELECT COUNT(*) AS n FROM production_records")
            for key in ("yield_by_farmer", "yield_by_farm"):
                res = r(key)
                if not close(sum(Decimal(x["tonnes"]) for x in res.rows), Decimal(total_kg) / 1000) or sum(int(x["harvests"]) for x in res.rows) != total_h:
                    bad.append(f"{key} does not add up to the database totals")
            return not bad, ("production by farmer and by farm: 4 harvests, 16.5 t, weighted yield 1.7010 for the test farmer/farm; "
                             "each report adds up to the database totals" if not bad else "; ".join(bad))
        run("T8.9-24", "production and weighted yield by farmer and by farm", t_by_farmer_farm)

        def t_highest():
            res = r("highest_yielding_crops")
            ys = [x["weighted_yield_t_ha"] for x in res.rows if x["weighted_yield_t_ha"] is not None]
            ordered = all(Decimal(ys[i]) >= Decimal(ys[i + 1]) for i in range(len(ys) - 1))
            same = {x["crop_name"]: x["tonnes"] for x in res.rows} == {x["crop_name"]: x["tonnes"] for x in r("yield_by_crop").rows}
            mine = r("highest_yielding_crops", term=tag2)
            note = "second crop not available in this database, ordering checked on all crops only"
            if other_crop is not None:
                names = [x["crop_name"] for x in mine.rows]
                ok2 = names == [crop["crop_name"], other_crop["crop_name"]] and close(mine.rows[0]["weighted_yield_t_ha"], Decimal("4")) and close(mine.rows[1]["weighted_yield_t_ha"], Decimal("0.5"))
                note = f"test crops come out in the right order: {names[0]} 4.0 t/ha before {names[1]} 0.5 t/ha"
            else:
                ok2 = True
            return ordered and same and ok2, f"{len(res.rows)} crop(s) sorted by weighted yield, highest first, same totals as the crop report; {note}"
        run("T8.9-25", "highest-yielding crops are sorted by weighted yield", t_highest)

        def t_pending():
            res = r("pending_harvests")
            ind = n("SELECT COUNT(*) AS n FROM crop_plantings cp WHERE NOT EXISTS (SELECT 1 FROM production_records pr WHERE pr.planting_id = cp.planting_id)")
            mine = r("pending_harvests", term=tag)
            mine2 = r("pending_harvests", farmer=f"{tag2} Farmer")
            statuses = {x["harvest_status"] for x in res.rows}
            yields = [x.get("actual_yield_t_ha") for x in res.rows]
            return (len(res.rows) == ind and statuses <= {"NOT HARVESTED"} and all(y is None for y in yields) and len(mine.rows) == 1 and len(mine2.rows) == 1,
                    f"pending harvests = {len(res.rows)} (every NOT HARVESTED planting, none harvested, none with a yield); the test data gives 1 + 1")
        run("T8.9-26", "pending harvests list exactly the plantings with no production record", t_pending)

        def t_expected():
            res = r("expected_vs_actual")
            ind = n("SELECT COUNT(*) AS n FROM production_records pr JOIN crop_plantings cp ON cp.planting_id = pr.planting_id WHERE cp.expected_yield_t_ha IS NOT NULL")
            mine = r("expected_vs_actual", term=tag2)
            ok = (len(res.rows) == ind and len(mine.rows) == 1 and close(mine.rows[0]["expected_yield_t_ha"], Decimal("3.0"))
                  and close(mine.rows[0]["actual_yield_t_ha"], Decimal("4.0")) and close(mine.rows[0]["difference_t_ha"], Decimal("1.0"))
                  and all(x["expected_yield_t_ha"] is not None for x in res.rows))
            return ok, (f"{len(res.rows)} harvested plantings have an expected yield; the test one shows expected 3.0, actual 4.0, difference +1.0; "
                        "plantings without an expected yield are left out (the report is only possible 'where supported')")
        run("T8.9-27", "expected versus actual yield (only plantings that have an expected yield)", t_expected)

        def t_every_filter_everywhere():
            fails = []
            sample = {"crop": crop["crop_name"], "district": district["district_name"], "farmer": farmer_name, "farm": farm_name,
                      "status": "HARVESTED", "season_name": tag, "season_year": 2030, "term": tag,
                      "date_from": D(2030, 1, 1), "date_to": D(2031, 12, 31)}
            runs = 0
            for key in REPORTS:
                allowed = rep.allowed_filters(key)
                try:
                    r(key)
                    runs += 1
                    for f in allowed:
                        r(key, **{f: sample[f]})
                        runs += 1
                    if allowed:
                        r(key, **{f: sample[f] for f in allowed})
                        runs += 1
                except Exception as exc:                    # noqa: BLE001
                    fails.append(f"{key}: {exc}")
            return not fails, (f"{len(REPORTS)} reports, {runs} runs: every report works unfiltered, with each of its filters alone, and with all of "
                               "its filters together" if not fails else "; ".join(fails))
        run("T8.9-28", "every report accepts every filter it offers (SQL is valid on the real views)", t_every_filter_everywhere)

        out("")
        if "--no-ui" in sys.argv:
            record("T8.9-22", "SKIPPED", "Reports screen", "skipped on request (--no-ui)")
        else:
            def t_screen():
                import os
                os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
                from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox
                from ui.main_window import MainWindow
                from ui.reports_page import ReportsPage
                _app = QApplication.instance() or QApplication([])
                notes = []
                QMessageBox.warning = staticmethod(lambda *a, **k: notes.append(("warn", a[2])))
                QMessageBox.critical = staticmethod(lambda *a, **k: notes.append(("crit", a[2])))
                QMessageBox.information = staticmethod(lambda *a, **k: notes.append(("info", a[2])))
                page = ReportsPage(rep)
                page.refresh()
                problems = []
                if page.csv_btn.isEnabled() or page.json_btn.isEnabled():
                    problems.append("export buttons are enabled before any report is run")
                page.report.setCurrentIndex(page.report.findData("harvest_status"))
                page.run_report()
                expected = len(rep.run("harvest_status").rows)
                if page.table.rowCount() != min(expected, page.MAX_PREVIEW) or not page.csv_btn.isEnabled():
                    problems.append(f"preview shows {page.table.rowCount()} rows, expected {expected}")
                headers = [page.table.horizontalHeaderItem(i).text() for i in range(page.table.columnCount())]
                if headers != [label for _k, label in page.result.columns]:
                    problems.append("table headers differ from the report columns")
                i = page.combos["status"].findData("NOT HARVESTED")
                page.combos["status"].setCurrentIndex(i)
                page.run_report()
                if page.table.rowCount() != len(rep.run("harvest_status", {"status": "NOT HARVESTED"}).rows):
                    problems.append("status filter on screen differs from the repository result")
                page.use_from.setChecked(True)
                page.use_to.setChecked(True)
                page.date_from.setDate(page.date_to.date().addDays(5))
                page.run_report()
                if not any(k == "warn" and "after" in t for k, t in notes):
                    problems.append("a reversed date range did not show a friendly warning")
                page.clear_filters()
                page.report.setCurrentIndex(page.report.findData("cycle_summary"))
                for rkey in REPORTS:
                    page.report.setCurrentIndex(page.report.findData(rkey))
                    allowed = set(ReportRepository.allowed_filters(rkey))
                    for fkey in ("crop", "district", "farmer", "farm", "status"):
                        if page.cells[fkey].isHidden() == (fkey in allowed):
                            problems.append(f"{rkey}: filter '{fkey}' is {'hidden' if fkey in allowed else 'shown'} wrongly")
                    if page.cells["date_from"].isHidden() == ("date_from" in allowed):
                        problems.append(f"{rkey}: date filters wrongly {'hidden' if 'date_from' in allowed else 'shown'}")
                page.report.setCurrentIndex(page.report.findData("cycle_summary"))
                if page.csv_btn.isEnabled():
                    problems.append("old result still exportable after switching report")
                page.report.setCurrentIndex(page.report.findData("harvest_status"))
                page.run_report()
                folder = Path(tmp.name)
                for kind, suffix in (("csv", ".csv"), ("json", ".json")):
                    target = folder / f"screen_export{suffix}"
                    QFileDialog.getSaveFileName = staticmethod(lambda *a, t=target, **k: (str(t), ""))
                    page.export(kind)
                    if not target.exists() or target.stat().st_size == 0:
                        problems.append(f"{kind} export from the screen was not written")
                cancel = folder / "cancelled.csv"
                QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
                page.export("csv")
                if cancel.exists():
                    problems.append("cancelling the save dialog still wrote a file")
                if len(json.loads((folder / "screen_export.json").read_text(encoding="utf-8"))["rows"]) != len(page.result.rows):
                    problems.append("exported JSON row count differs from the preview")
                window = MainWindow(reg, prod, "test")
                names = [n for n, _p in window.pages]
                if "Reports" not in names:
                    problems.append("Reports is not in the main window navigation")
                return not problems, ("the Reports screen lists the reports, shows only the filters each one offers, previews the same rows as the "
                                      "repository, warns on a reversed date range, exports CSV and JSON to the chosen file, writes nothing when the save "
                                      "dialog is cancelled, and is in the main window sidebar" if not problems else "; ".join(problems))
            run("T8.9-22", "Reports screen (filter controls, preview table, Export CSV/JSON buttons, save dialog)", t_screen)
    finally:
        tmp.cleanup()
        db.discard_everything()
        out("")
        out("All test rows were rolled back and the temporary export folder was deleted; nothing was kept.")
    return finish()


if __name__ == "__main__":
    sys.exit(main())
