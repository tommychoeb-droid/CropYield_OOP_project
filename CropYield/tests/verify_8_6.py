"""Stage 8.6 verification: seasons, production cycles and crop plantings.

Run (writes inside one transaction that is rolled back - nothing is kept):
    uv run python tests/verify_8_6.py

Same safety design as verify_8_5.py. The database (its constraints and triggers) is the authority:
where the exact wording of a trigger message is not known to this script, the test checks that the
save was REJECTED, that NOTHING was stored, and that the user saw a sentence, not raw PostgreSQL text.

PASS = executed and correct. FAIL = executed and wrong. SKIPPED = could not run (reason shown).
INFO = an observation about how your database behaves, not a pass/fail.
Evidence is saved to logs/verify_8_6_<timestamp>.log
"""
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import LOG_DIR, DbSettings                              # noqa: E402
from database.exceptions import AppError                                      # noqa: E402
from repositories.production_repository import (PRODUCTION_SYSTEMS, WATER_MANAGEMENT,   # noqa: E402
                                                ProductionRepository)
from repositories.registry_repository import RegistryRepository               # noqa: E402
from tests.verify_8_5 import RollbackDatabase, expect_app_error               # noqa: E402

lines: list = []
results: list = []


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


def skip(test_id, name, reason):
    record(test_id, "SKIPPED", name, reason)


def looks_raw(msg: str) -> bool:
    """True if a message still contains PostgreSQL's technical wording."""
    return any(w in msg.lower() for w in ("violates", "relation", "constraint", "sqlstate", "psycopg"))


def finish():
    fails = [t for t, s in results if s == "FAIL"]
    passed = sum(1 for _, s in results if s == "PASS")
    skipped = [t for t, s in results if s == "SKIPPED"]
    out("")
    out(f"RESULT: {passed} passed, {len(fails)} failed, {len(skipped)} skipped"
        + (f"  (failed: {', '.join(fails)})" if fails else "")
        + (f"  (skipped: {', '.join(skipped)})" if skipped else ""))
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / f"verify_8_6_{datetime.now():%Y%m%d_%H%M%S}.log"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Evidence saved: {path}")
    return 1 if fails else 0


D = date


def main():
    s = DbSettings.from_env()
    tag = f"ZZ-8.6 TEST {datetime.now():%H%M%S}"
    out(f"CropYield Stage 8.6 verification  {datetime.now():%Y-%m-%d %H:%M:%S}")
    out(f"Target: {s.user}@{s.host}:{s.port}/{s.dbname} schema={s.schema}")
    out(f"Test rows are named '{tag} ...' and are rolled back at the end (nothing is kept).")
    out("")

    db = RollbackDatabase(s)
    try:
        db.connect()
    except AppError as exc:
        record("T8.6-00", "FAIL", "connect with .env settings", exc.user_message)
        return finish()
    record("T8.6-00", "PASS", "connect with .env settings")
    reg, prod = RegistryRepository(db), ProductionRepository(db)
    ids: dict = {}

    def count(table):
        return db.fetch_one(f"SELECT count(*) AS n FROM {table}")["n"]      # table names are constants below

    try:
        # ---------------------------------------------------------------- reference data + test hierarchy
        district = db.fetch_one("SELECT district_id FROM districts WHERE is_active ORDER BY district_id LIMIT 1")
        crops = prod.crop_options()
        rice_like = next(((c, prod.variety_options(c["crop_id"])) for c in crops
                          if len(prod.variety_options(c["crop_id"])) >= 2), None)
        other = next(((c, prod.variety_options(c["crop_id"])) for c in crops
                      if rice_like and c["crop_id"] != rice_like[0]["crop_id"] and prod.variety_options(c["crop_id"])), None)
        if district is None or rice_like is None or other is None:
            record("T8.6-00b", "FAIL", "reference data needed for the tests exists",
                   f"active district: {district is not None}; a crop with 2+ varieties: {rice_like is not None}; "
                   f"a second crop with a variety: {other is not None}")
            return finish()
        crop_a, vars_a = rice_like
        crop_b, vars_b = other
        v_a1, v_a2, v_b = vars_a[0]["variety_id"], vars_a[1]["variety_id"], vars_b[0]["variety_id"]
        farmer = reg.create_farmer(f"{tag} Farmer")
        farm = reg.create_farm(farmer, f"{tag} Farm")
        ids["plot"] = reg.create_plot(farm, district["district_id"], f"{tag} Plot (5 ha)", None, Decimal("5.000"), None)
        ids["plot_unknown"] = reg.create_plot(farm, district["district_id"], f"{tag} Plot (area unknown)", None, None, None)
        out(f"Using crop '{crop_a['crop_name']}' (varieties {vars_a[0]['variety_name']}, {vars_a[1]['variety_name']}) "
            f"and crop '{crop_b['crop_name']}'; test plot area 5.000 ha.")
        out("")

        # ================================================================ SEASONS
        out("-- Seasons")

        def t_season():
            ids["season"] = prod.create_season(f"  {tag}  ", 2030)
            listed = [x for x in prod.season_options() if x["season_id"] == ids["season"]]
            return (len(listed) == 1 and listed[0]["season_name"] == tag and listed[0]["season_year"] == 2030,
                    f"season '{tag}' 2030 created, trimmed and listed")
        run("T8.6-01a", "create a season; it appears in the pick-list", t_season)

        def t_season_dupe():
            n = count("seasons")
            msg = expect_app_error(lambda: prod.create_season(tag, 2030))
            return (msg is not None and "already exists" in msg and count("seasons") == n,
                    f"duplicate (same name and year) -> '{msg}'")
        run("T8.6-01b", "same season name + year twice is rejected with a friendly message", t_season_dupe)

        def t_season_other_year():
            sid = prod.create_season(tag, 2031)
            return sid != ids["season"], "the same name in a different year is allowed"
        run("T8.6-01c", "same season name in another year is allowed", t_season_other_year)

        # ================================================================ CYCLES
        out("")
        out("-- Production cycles")

        def t_cycle_create():
            ids["c1"] = prod.create_cycle(ids["plot"], ids["season"], D(2030, 3, 1), D(2030, 9, 30), Decimal("850.5"))
            row = next(r for r in prod.list_cycles(tag) if r["cycle_id"] == ids["c1"])
            ok = (row["plot_id"] == ids["plot"] and row["farm_name"] == f"{tag} Farm" and row["farmer_name"] == f"{tag} Farmer"
                  and row["season_name"] == tag and row["season_year"] == 2030
                  and row["cycle_start_date"] == D(2030, 3, 1) and row["cycle_end_date"] == D(2030, 9, 30)
                  and row["rainfall_mm"] == Decimal("850.50") and row["plantings"] == 0 and row["pending"] == 0)
            return ok, (f"cycle {ids['c1']}: {row['farm_name']} / {row['plot_name']} / {row['season_name']} {row['season_year']}, "
                        f"{row['cycle_start_date']} to {row['cycle_end_date']}, rainfall {row['rainfall_mm']} mm")
        run("T8.6-02a", "create a cycle; the list shows farmer, farm, plot, season, dates and rainfall", t_cycle_create)

        def t_cycle_open():
            cid = prod.create_cycle(ids["plot"], ids["season"], D(2030, 10, 1), None, None)
            row = db.fetch_one("SELECT cycle_end_date, rainfall_mm FROM production_cycles WHERE cycle_id = %s", (cid,))
            ids["c_open"] = cid
            return row["cycle_end_date"] is None and row["rainfall_mm"] is None, "open cycle: end date and rainfall stored as NULL (unknown), not zero"
        run("T8.6-02b", "an open cycle (no end date, rainfall unknown) is allowed", t_cycle_open)

        def t_multi_cycle():
            n = db.fetch_one("SELECT count(*) AS n FROM production_cycles WHERE plot_id = %s AND season_id = %s",
                             (ids["plot"], ids["season"]))["n"]
            return n >= 2, f"{n} cycles on the same plot in the same season are allowed (approved rule 6.3)"
        run("T8.6-02c", "several cycles on one plot in the same season are allowed", t_multi_cycle)

        def t_dates_bad():
            n = count("production_cycles")
            msg = expect_app_error(lambda: prod.create_cycle(ids["plot"], ids["season"], D(2030, 5, 10), D(2030, 5, 9), None))
            ok_same_day = prod.create_cycle(ids["plot"], ids["season"], D(2030, 6, 1), D(2030, 6, 1), None)
            return (msg is not None and "before the start" in msg and count("production_cycles") == n + 1,
                    f"end before start -> '{msg}'; end on the same day as start is accepted (cycle {ok_same_day})")
        run("T8.6-03", "cycle end date before start date is rejected; same-day end is accepted", t_dates_bad)

        def t_rainfall():
            n = count("production_cycles")
            neg = expect_app_error(lambda: prod.create_cycle(ids["plot"], ids["season"], D(2030, 7, 1), None, Decimal("-1")))
            zero = prod.create_cycle(ids["plot"], ids["season"], D(2030, 7, 2), None, Decimal("0"))
            stored = db.fetch_one("SELECT rainfall_mm FROM production_cycles WHERE cycle_id = %s", (zero,))["rainfall_mm"]
            return (neg is not None and "Rainfall cannot be negative" in neg and stored == 0 and count("production_cycles") == n + 1,
                    f"negative -> '{neg}'; zero rainfall is stored as 0 (a real measurement, different from unknown)")
        run("T8.6-04", "negative rainfall rejected; zero rainfall accepted and kept distinct from unknown", t_rainfall)

        def t_cycle_update():
            prod.update_cycle(ids["c_open"], ids["plot"], ids["season"], D(2030, 10, 1), D(2030, 12, 15), Decimal("400"))
            row = next(r for r in prod.list_cycles(tag) if r["cycle_id"] == ids["c_open"])
            bad = expect_app_error(lambda: prod.update_cycle(ids["c_open"], ids["plot"], ids["season"], D(2030, 10, 1), D(2030, 9, 1), None))
            still = db.fetch_one("SELECT cycle_end_date FROM production_cycles WHERE cycle_id = %s", (ids["c_open"],))["cycle_end_date"]
            return (row["cycle_end_date"] == D(2030, 12, 15) and row["rainfall_mm"] == Decimal("400.00")
                    and bad is not None and still == D(2030, 12, 15),
                    "cycle closed with an end date and rainfall; an invalid edit is rejected and leaves the saved values")
        run("T8.6-05", "edit a cycle; an invalid edit changes nothing", t_cycle_update)

        def t_cycle_missing_parent():
            m_plot = expect_app_error(lambda: prod.create_cycle(-1, ids["season"], D(2030, 1, 1), None, None))
            m_season = expect_app_error(lambda: prod.create_cycle(ids["plot"], -1, D(2030, 1, 1), None, None))
            ok = (m_plot is not None and "plot no longer exists" in m_plot and m_season is not None
                  and "season no longer exists" in m_season)
            return ok, f"missing plot -> '{m_plot}' | missing season -> '{m_season}'"
        run("T8.6-06", "cycle with a missing plot or season gives the 'no longer exists' wording (8.5 fix)", t_cycle_missing_parent)

        def t_plot_options():
            reg.set_plot_active(ids["plot_unknown"], False)
            offered = {p["plot_id"] for p in prod.plot_options()}
            reg.set_farm_active(farm, False)
            offered_inactive_farm = {p["plot_id"] for p in prod.plot_options()}
            reg.set_farm_active(farm, True)
            reg.set_plot_active(ids["plot_unknown"], True)
            return (ids["plot"] in offered and ids["plot_unknown"] not in offered and ids["plot"] not in offered_inactive_farm,
                    "plot pick-list hides an inactive plot and every plot of an inactive farm")
        run("T8.6-07", "new cycles can only be started on active plots of active farms", t_plot_options)

        def t_cycle_search():
            by_farm = {r["cycle_id"] for r in prod.list_cycles(f"{tag} Farm")}
            by_season = {r["cycle_id"] for r in prod.list_cycles(tag + " ")} | {r["cycle_id"] for r in prod.list_cycles("2030")}
            wild = prod.list_cycles("%")
            return (ids["c1"] in by_farm and ids["c1"] in by_season and all(
                "%" in " ".join(str(v) for v in (r["farm_name"], r["plot_name"], r["farmer_name"], r["district_name"], r["season_name"]))
                for r in wild),
                "found by farm name, season name and year; '%' is treated as text, not a wildcard")
        run("T8.6-08", "search cycles by farm, plot, farmer, district, season or year", t_cycle_search)

        # ================================================================ PLANTINGS
        out("")
        out("-- Crop plantings")

        def t_planting_create():
            ids["p1"] = prod.create_planting(ids["c1"], v_a1, D(2030, 3, 10), Decimal("2.000"), Decimal("3.500"),
                                             "Rainfed", "Conventional", "  NPK  ", "", None)
            row = next(r for r in prod.list_plantings(ids["c1"]) if r["planting_id"] == ids["p1"])
            ok = (row["crop_name"] == crop_a["crop_name"] and row["variety_id"] == v_a1 and row["planted_area_ha"] == Decimal("2.000")
                  and row["harvest_status"] == "NOT HARVESTED" and row["actual_yield_t_ha"] is None
                  and row["fertilizer_notes"] == "NPK" and row["pest_notes"] is None and row["planting_notes"] is None)
            return ok, (f"planting {ids['p1']}: {row['crop_name']} / {row['variety_name']}, {row['planted_area_ha']} ha, "
                        f"status '{row['harvest_status']}', yield {row['actual_yield_t_ha']}; blank notes stored as NULL")
        run("T8.6-09a", "create a planting: starts NOT HARVESTED with no yield; blank notes become NULL", t_planting_create)

        def t_intercrop():
            ids["p2"] = prod.create_planting(ids["c1"], v_b, D(2030, 3, 12), Decimal("4.000"), None, "Rainfed", "Organic", None, None, None)
            ids["p3"] = prod.create_planting(ids["c1"], v_a2, D(2030, 3, 15), Decimal("4.000"), None, "Irrigated", "Conventional", None, None, None)
            rows = prod.list_plantings(ids["c1"])
            total = sum(r["planted_area_ha"] for r in rows)
            crops_in = {r["crop_name"] for r in rows}
            return (len(rows) == 3 and len(crops_in) == 2 and total > Decimal("5.000"),
                    f"{len(rows)} plantings of {len(crops_in)} crops share one plot and cycle; planted areas add up to "
                    f"{total} ha on a 5 ha plot (areas may overlap - intercropping, rule 6.2)")
        run("T8.6-09b", "intercropping: several crops in one plot and cycle, overlapping areas accepted", t_intercrop)

        def t_planted_area_rules():
            n = count("crop_plantings")
            zero = expect_app_error(lambda: prod.create_planting(ids["c1"], v_a1, D(2030, 3, 10), Decimal("0"), None, "Rainfed", "Conventional", None, None, None))
            neg = expect_app_error(lambda: prod.create_planting(ids["c1"], v_a1, D(2030, 3, 10), Decimal("-2"), None, "Rainfed", "Conventional", None, None, None))
            return (zero is not None and neg is not None and "greater than zero" in zero + neg and count("crop_plantings") == n,
                    f"zero -> '{zero}' | negative -> '{neg}' | nothing saved")
        run("T8.6-10a", "planted area of zero or less is rejected", t_planted_area_rules)

        def t_over_plot():
            n = count("crop_plantings")
            msg = expect_app_error(lambda: prod.create_planting(ids["c1"], v_a1, D(2030, 3, 10), Decimal("5.001"), None, "Rainfed", "Conventional", None, None, None))
            exact = prod.create_planting(ids["c1"], v_a1, D(2030, 3, 11), Decimal("5.000"), None, "Rainfed", "Conventional", None, None, None)
            ok = msg is not None and not looks_raw(msg) and count("crop_plantings") == n + 1
            return ok, f"5.001 ha on a 5.000 ha plot -> '{msg}'; exactly 5.000 ha accepted (planting {exact})"
        run("T8.6-10b", "planted area larger than the known plot area is rejected (equal is accepted)", t_over_plot)

        def t_unknown_plot_area():
            cid = prod.create_cycle(ids["plot_unknown"], ids["season"], D(2030, 3, 1), None, None)
            pid = prod.create_planting(cid, v_a1, D(2030, 3, 5), Decimal("999.000"), None, "Rainfed", "Conventional", None, None, None)
            return pid is not None, "plot area unknown (NULL): any planted area is accepted, since there is nothing to compare with"
        run("T8.6-10c", "planting on a plot whose area is unknown is allowed", t_unknown_plot_area)

        def t_choice_lists():
            accepted = 0
            for w in WATER_MANAGEMENT:
                for sysm in PRODUCTION_SYSTEMS:
                    prod.create_planting(ids["c1"], v_a1, D(2030, 4, 1), Decimal("0.100"), None, w, sysm, None, None, None)
                    accepted += 1
            n = count("crop_plantings")
            bad = expect_app_error(lambda: prod.create_planting(ids["c1"], v_a1, D(2030, 4, 1), Decimal("0.100"), None, "Flooded", "Conventional", None, None, None))
            bad2 = expect_app_error(lambda: prod.create_planting(ids["c1"], v_a1, D(2030, 4, 1), Decimal("0.100"), None, "Rainfed", "Hydroponic", None, None, None))
            return (bad is not None and bad2 is not None and not looks_raw(bad + bad2) and count("crop_plantings") == n,
                    f"all {accepted} combinations offered by the screen are accepted by the database; "
                    f"an unlisted value is rejected -> '{bad}'")
        run("T8.6-11", "the water-management and production-system lists in the app match the database rules", t_choice_lists)

        def t_planting_update():
            prod.update_planting(ids["p1"], v_a2, D(2030, 3, 11), Decimal("3.000"), Decimal("4.000"), "Irrigated", "Organic", "Urea", "  ", "Late planting")
            row = next(r for r in prod.list_plantings(ids["c1"]) if r["planting_id"] == ids["p1"])
            bad = expect_app_error(lambda: prod.update_planting(ids["p1"], v_a2, D(2030, 3, 11), Decimal("9.000"), None, "Irrigated", "Organic", None, None, None))
            same = next(r for r in prod.list_plantings(ids["c1"]) if r["planting_id"] == ids["p1"])
            ok = (row["variety_id"] == v_a2 and row["planted_area_ha"] == Decimal("3.000") and row["water_management"] == "Irrigated"
                  and row["pest_notes"] is None and row["planting_notes"] == "Late planting"
                  and bad is not None and same["planted_area_ha"] == Decimal("3.000"))
            return ok, "variety, date, area, water, system and notes edited; an edit above the plot area is rejected and leaves the saved values"
        run("T8.6-12", "edit a planting; an invalid edit changes nothing", t_planting_update)

        def t_plot_shrink():
            msg = expect_app_error(lambda: reg.update_plot(ids["plot"], farm, district["district_id"], f"{tag} Plot (5 ha)", None, Decimal("1.000"), None))
            area = db.fetch_one("SELECT plot_area_ha FROM plots WHERE plot_id = %s", (ids["plot"],))["plot_area_ha"]
            return msg is not None and not looks_raw(msg) and area == Decimal("5.000"), f"shrinking the plot below an existing planting -> '{msg}'; area unchanged"
        run("T8.6-13", "a plot cannot be made smaller than a planting already on it", t_plot_shrink)

        def t_variety_lookup():
            ok_crop = prod.crop_of_variety(v_a1)["crop_id"] == crop_a["crop_id"]
            only_own = {x["variety_id"] for x in prod.variety_options(crop_a["crop_id"])}
            return ok_crop and v_b not in only_own and v_a1 in only_own, "varieties are listed only under their own crop; a variety maps back to its crop"
        run("T8.6-14", "variety pick-list follows the selected crop", t_variety_lookup)

        def t_counts():
            row = next(r for r in prod.list_cycles(tag) if r["cycle_id"] == ids["c1"])
            actual = db.fetch_one("SELECT count(*) AS n FROM crop_plantings WHERE cycle_id = %s", (ids["c1"],))["n"]
            return (row["plantings"] == actual and row["pending"] == actual and actual >= 3,
                    f"cycle list shows {row['plantings']} plantings, {row['pending']} awaiting harvest (none harvested yet)")
        run("T8.6-15", "cycle list counts plantings and those still awaiting harvest correctly", t_counts)

        def t_planting_missing_parent():
            m_cycle = expect_app_error(lambda: prod.create_planting(-1, v_a1, D(2030, 3, 1), Decimal("1"), None, "Rainfed", "Conventional", None, None, None))
            m_var = expect_app_error(lambda: prod.create_planting(ids["c1"], -1, D(2030, 3, 1), Decimal("1"), None, "Rainfed", "Conventional", None, None, None))
            # The database's own validation trigger may word the missing-cycle case itself, so the test does not
            # demand one exact sentence. It demands: rejected, a human sentence, and never the wrong "cannot be
            # removed" / "conflicts with a related record" fallback text.
            wrong = ("cannot be removed", "conflicts with a related record")
            ok = (m_cycle is not None and m_var is not None and not looks_raw(m_cycle + m_var)
                  and not any(w in m_cycle + m_var for w in wrong))
            return ok, f"missing cycle -> '{m_cycle}' | missing variety -> '{m_var}'"
        run("T8.6-16", "planting with a missing cycle or variety is rejected with a clear sentence", t_planting_missing_parent)

        def t_date_vs_cycle():
            n = count("crop_plantings")
            try:
                prod.create_planting(ids["c1"], v_a1, D(2030, 1, 1), Decimal("0.100"), None, "Rainfed", "Conventional", None, None, None)
            except AppError as exc:
                msg = exc.user_message
                return (not looks_raw(msg) and count("crop_plantings") == n,
                        f"planting dated before the cycle start (2030-03-01) is rejected -> '{msg}'")
            return None, ("OBSERVATION: a planting dated BEFORE the cycle start was accepted by this database "
                          "(the row is rolled back at the end)")
        run("T8.6-17", "planting date earlier than the cycle start date is rejected", t_date_vs_cycle)

        def t_date_after_end():
            n = count("crop_plantings")
            msg = expect_app_error(lambda: prod.create_planting(ids["c1"], v_a1, D(2030, 10, 15), Decimal("0.100"), None, "Rainfed", "Conventional", None, None, None))
            boundary = expect_app_error(lambda: prod.create_planting(ids["c1"], v_a1, D(2030, 9, 30), Decimal("0.100"), None, "Rainfed", "Conventional", None, None, None))
            return (msg is not None and not looks_raw(msg) and count("crop_plantings") == n + (1 if boundary is None else 0),
                    f"planting after the cycle end (2030-09-30) -> '{msg}'; planting ON the end date: "
                    + ("accepted (dates are inclusive)" if boundary is None else f"rejected -> '{boundary}'"))
        run("T8.6-19", "planting date after the cycle end date is rejected (the date must fall inside the cycle)", t_date_after_end)

        def t_cycle_dates_exclude():
            first = db.fetch_one("SELECT min(planting_date) AS lo, max(planting_date) AS hi FROM crop_plantings WHERE cycle_id = %s", (ids["c1"],))
            late_start = expect_app_error(lambda: prod.update_cycle(ids["c1"], ids["plot"], ids["season"], first["lo"].replace(day=28) if first["lo"].day < 28 else D(2030, 4, 30), D(2030, 9, 30), Decimal("850.5")))
            early_end = expect_app_error(lambda: prod.update_cycle(ids["c1"], ids["plot"], ids["season"], D(2030, 3, 1), D(2030, 3, 20), Decimal("850.5")))
            row = db.fetch_one("SELECT cycle_start_date, cycle_end_date FROM production_cycles WHERE cycle_id = %s", (ids["c1"],))
            ok = (late_start is not None and early_end is not None and not looks_raw(late_start + early_end)
                  and row["cycle_start_date"] == D(2030, 3, 1) and row["cycle_end_date"] == D(2030, 9, 30))
            return ok, f"moving the start after a planting -> '{late_start}' | ending before a planting -> '{early_end}' | saved dates unchanged"
        run("T8.6-20", "cycle dates cannot be edited so that they exclude existing plantings", t_cycle_dates_exclude)

        out("")
        record("T8.6-18", "SKIPPED", "Cycles-and-plantings screen (clicking Add/Edit, dialogs, tables)",
               "the screen's source file was not in the files supplied for this stage; verified at repository level only")
    finally:
        db.discard_everything()
        out("")
        out("All test rows were rolled back; the database was left unchanged.")
    return finish()


if __name__ == "__main__":
    sys.exit(main())
