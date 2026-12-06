"""SQL for seasons, production cycles, crop plantings, harvests and the dashboard analytics.

Rules followed here (all explainable in the presentation):
* every query is parameterised (%s) - user text is never pasted into SQL;
* a harvest is saved ONLY through the stored procedure sp_record_harvest;
* status and yield come from the database views / fn_calculate_actual_yield, not from Python arithmetic;
* actual yield always uses ACTUAL harvested area, never planted area;
* 'NOT HARVESTED' (no production record) and 'HARVESTED - ZERO PRODUCTION' are different states.
"""
from __future__ import annotations

from database.connection import Database

WATER_MANAGEMENT = ("Rainfed", "Irrigated", "Supplementary irrigation")      # ck_crop_plantings_water_management
PRODUCTION_SYSTEMS = ("Conventional", "Organic")                              # ck_crop_plantings_production_system


class ProductionRepository:
    def __init__(self, db: Database):
        self.db = db

    # ------------------------------------------------------------------ seasons
    def season_options(self) -> list:
        return self.db.fetch_all(
            "SELECT season_id, season_name, season_year FROM seasons WHERE is_active "
            "ORDER BY season_year DESC, season_name")

    def create_season(self, name: str, year: int) -> int:
        with self.db.transaction() as cur:
            cur.execute("INSERT INTO seasons (season_name, season_year) VALUES (btrim(%s), %s) RETURNING season_id",
                        (name, year))
            return cur.fetchone()["season_id"]

    # ------------------------------------------------------------------ crops
    def crop_options(self) -> list:
        return self.db.fetch_all("SELECT crop_id, crop_name FROM crops WHERE is_active ORDER BY crop_name")

    def variety_options(self, crop_id: int) -> list:
        return self.db.fetch_all(
            "SELECT variety_id, variety_name FROM crop_varieties WHERE is_active AND crop_id = %s "
            "ORDER BY variety_name", (crop_id,))

    # ------------------------------------------------------------------ cycles
    def plot_options(self) -> list:
        return self.db.fetch_all(
            """SELECT p.plot_id, p.plot_name, fm.farm_name, f.farmer_name, d.district_name, p.plot_area_ha
               FROM plots p JOIN farms fm ON fm.farm_id = p.farm_id JOIN farmers f ON f.farmer_id = fm.farmer_id
               JOIN districts d ON d.district_id = p.district_id
               WHERE p.is_active AND fm.is_active
               ORDER BY lower(fm.farm_name), lower(p.plot_name)""")

    def list_cycles(self, term: str = "") -> list:
        pattern = _like(term)
        return self.db.fetch_all(
            """SELECT pc.cycle_id, pc.plot_id, pc.season_id, p.plot_name, fm.farm_name, f.farmer_name,
                      d.district_name, p.plot_area_ha, s.season_name, s.season_year,
                      pc.cycle_start_date, pc.cycle_end_date, pc.rainfall_mm,
                      COUNT(cp.planting_id) AS plantings,
                      COUNT(cp.planting_id) FILTER (WHERE pr.production_id IS NULL) AS pending
               FROM production_cycles pc
               JOIN plots p ON p.plot_id = pc.plot_id
               JOIN farms fm ON fm.farm_id = p.farm_id
               JOIN farmers f ON f.farmer_id = fm.farmer_id
               JOIN districts d ON d.district_id = p.district_id
               JOIN seasons s ON s.season_id = pc.season_id
               LEFT JOIN crop_plantings cp ON cp.cycle_id = pc.cycle_id
               LEFT JOIN production_records pr ON pr.planting_id = cp.planting_id
               WHERE (fm.farm_name ILIKE %s OR p.plot_name ILIKE %s OR f.farmer_name ILIKE %s
                      OR d.district_name ILIKE %s OR s.season_name ILIKE %s OR s.season_year::text ILIKE %s)
               GROUP BY pc.cycle_id, pc.plot_id, pc.season_id, p.plot_name, fm.farm_name, f.farmer_name,
                        d.district_name, p.plot_area_ha, s.season_name, s.season_year,
                        pc.cycle_start_date, pc.cycle_end_date, pc.rainfall_mm
               ORDER BY pc.cycle_start_date DESC, pc.cycle_id DESC""",
            (pattern,) * 6)

    def create_cycle(self, plot_id, season_id, start, end, rainfall) -> int:
        with self.db.transaction() as cur:
            cur.execute(
                """INSERT INTO production_cycles (plot_id, season_id, cycle_start_date, cycle_end_date, rainfall_mm)
                   VALUES (%s, %s, %s, %s, %s) RETURNING cycle_id""", (plot_id, season_id, start, end, rainfall))
            return cur.fetchone()["cycle_id"]

    def update_cycle(self, cycle_id, plot_id, season_id, start, end, rainfall) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """UPDATE production_cycles SET plot_id = %s, season_id = %s, cycle_start_date = %s,
                          cycle_end_date = %s, rainfall_mm = %s WHERE cycle_id = %s""",
                (plot_id, season_id, start, end, rainfall, cycle_id))

    # ------------------------------------------------------------------ plantings
    def list_plantings(self, cycle_id: int) -> list:
        """Plantings of one cycle. Status and yield come from the view (single source of truth)."""
        return self.db.fetch_all(
            """SELECT cp.planting_id, cp.cycle_id, v.crop_name, v.variety_name, cp.variety_id, cp.planting_date,
                      cp.planted_area_ha, cp.expected_yield_t_ha, cp.water_management, cp.production_system,
                      cp.fertilizer_notes, cp.pest_notes, cp.planting_notes,
                      v.harvest_status, v.actual_yield_t_ha, v.harvested_production_kg, v.actual_harvested_area_ha
               FROM crop_plantings cp JOIN v_crop_planting_status v ON v.planting_id = cp.planting_id
               WHERE cp.cycle_id = %s ORDER BY cp.planting_date, cp.planting_id""", (cycle_id,))

    def crop_of_variety(self, variety_id: int):
        return self.db.fetch_one("SELECT crop_id FROM crop_varieties WHERE variety_id = %s", (variety_id,))

    def create_planting(self, cycle_id, variety_id, planting_date, area_ha, expected_yield, water, system,
                        fertilizer, pest, notes) -> int:
        with self.db.transaction() as cur:
            cur.execute(
                """INSERT INTO crop_plantings (cycle_id, variety_id, planting_date, planted_area_ha,
                          expected_yield_t_ha, water_management, production_system,
                          fertilizer_notes, pest_notes, planting_notes)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, NULLIF(btrim(%s), ''), NULLIF(btrim(%s), ''),
                           NULLIF(btrim(%s), '')) RETURNING planting_id""",
                (cycle_id, variety_id, planting_date, area_ha, expected_yield, water, system,
                 fertilizer, pest, notes))
            return cur.fetchone()["planting_id"]

    def update_planting(self, planting_id, variety_id, planting_date, area_ha, expected_yield, water, system,
                        fertilizer, pest, notes) -> None:
        with self.db.transaction() as cur:
            cur.execute(
                """UPDATE crop_plantings SET variety_id = %s, planting_date = %s, planted_area_ha = %s,
                          expected_yield_t_ha = %s, water_management = %s, production_system = %s,
                          fertilizer_notes = NULLIF(btrim(%s), ''), pest_notes = NULLIF(btrim(%s), ''),
                          planting_notes = NULLIF(btrim(%s), '')
                   WHERE planting_id = %s""",
                (variety_id, planting_date, area_ha, expected_yield, water, system, fertilizer, pest, notes,
                 planting_id))

    # ------------------------------------------------------------------ harvests
    def list_harvest_rows(self, status: str = "ALL", term: str = "") -> list:
        """One row per planting from v_crop_planting_status. status: ALL | PENDING | DONE."""
        pattern = _like(term)
        return self.db.fetch_all(
            """SELECT * FROM v_crop_planting_status
               WHERE (%s = 'ALL'
                      OR (%s = 'PENDING' AND harvest_status = 'NOT HARVESTED')
                      OR (%s = 'DONE' AND harvest_status <> 'NOT HARVESTED'))
                 AND (farmer_name ILIKE %s OR farm_name ILIKE %s OR crop_name ILIKE %s
                      OR district_name ILIKE %s OR plot_name ILIKE %s)
               ORDER BY (harvest_status <> 'NOT HARVESTED'), planting_date DESC, planting_id DESC""",
            (status, status, status, pattern, pattern, pattern, pattern, pattern))

    def record_harvest(self, planting_id, harvest_date, area_ha, production_kg, notes) -> list:
        """Save a harvest through the stored procedure. The procedure does not commit; transaction() does.
        Returns the RAISE NOTICE messages so the UI can confirm what the database said."""
        self.db.clear_notices()          # so the message returned below is from THIS call
        with self.db.transaction() as cur:
            cur.execute("CALL sp_record_harvest(%s::bigint, %s::date, %s::numeric, %s::numeric, %s::text)",
                        (planting_id, harvest_date, area_ha, production_kg, (notes or "").strip() or None))
        return [n.strip() for n in self.db.notices[-1:]]

    def planting_status(self, planting_id: int):
        return self.db.fetch_one("SELECT * FROM v_crop_planting_status WHERE planting_id = %s", (planting_id,))

    # ------------------------------------------------------------------ dashboard
    def dashboard_bundle(self) -> dict:
        """Everything the dashboard shows, read from the database in one go."""
        kpi = self.db.fetch_one(
            """SELECT
                 (SELECT COUNT(*) FROM farmers WHERE is_active)  AS farmers,
                 (SELECT COUNT(*) FROM farms   WHERE is_active)  AS farms,
                 (SELECT COUNT(*) FROM plots   WHERE is_active)  AS plots,
                 (SELECT COUNT(*) FROM production_cycles)        AS cycles,
                 (SELECT COUNT(*) FROM crop_plantings)           AS plantings,
                 (SELECT COUNT(*) FROM v_crop_planting_status WHERE harvest_status = 'NOT HARVESTED') AS pending,
                 (SELECT COUNT(*) FROM v_crop_planting_status WHERE harvest_status = 'HARVESTED') AS harvested,
                 (SELECT COUNT(*) FROM v_crop_planting_status
                    WHERE harvest_status = 'HARVESTED - ZERO PRODUCTION') AS zero_production,
                 (SELECT COALESCE(SUM(harvested_production_kg), 0) FROM production_records) AS production_kg,
                 (SELECT COALESCE(SUM(actual_harvested_area_ha), 0) FROM production_records) AS harvested_area_ha,
                 (SELECT (SUM(harvested_production_kg) / 1000.0) / NULLIF(SUM(actual_harvested_area_ha), 0)
                    FROM production_records) AS weighted_yield_t_ha,
                 (SELECT EXISTS (SELECT 1 FROM farms WHERE right(farm_name, 7) = ' (Demo)')) AS has_demo""")
        by_crop = self.db.fetch_all(
            """SELECT crop_name AS label, SUM(harvested_production_kg) / 1000.0 AS tonnes,
                      (SUM(harvested_production_kg) / 1000.0) / NULLIF(SUM(actual_harvested_area_ha), 0) AS yield_t_ha
               FROM v_actual_yield_by_planting GROUP BY crop_name ORDER BY tonnes DESC""")
        by_district = self.db.fetch_all(
            """SELECT district_name AS label, SUM(harvested_production_kg) / 1000.0 AS tonnes
               FROM v_actual_yield_by_planting GROUP BY district_name ORDER BY tonnes DESC""")
        by_season = self.db.fetch_all(
            """SELECT season_name || ' ' || season_year AS label, SUM(harvested_production_kg) / 1000.0 AS tonnes,
                      season_year, season_name
               FROM v_actual_yield_by_planting GROUP BY season_name, season_year
               ORDER BY season_year, season_name""")
        recent = self.db.fetch_all(
            """SELECT v.crop_name, v.farmer_name, v.farm_name, v.harvest_date, v.harvested_production_kg,
                      v.harvest_status, v.actual_yield_t_ha
               FROM production_records pr JOIN v_actual_yield_by_planting v ON v.production_id = pr.production_id
               ORDER BY pr.created_at DESC, pr.production_id DESC LIMIT 6""")
        return dict(kpi=kpi, by_crop=by_crop, by_district=by_district, by_season=by_season, recent=recent)


def _like(term: str) -> str:
    escaped = term.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
