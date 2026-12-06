"""SQL for the farmer -> farm -> plot registry (plus districts and dashboard counts).

Rules followed here:
* every query is parameterised (%s) - user text is never pasted into SQL;
* nothing is deleted: records are deactivated with is_active (all FKs are ON DELETE RESTRICT);
* NULL plot area / soil means "unknown", never zero.
"""
from __future__ import annotations

from database.connection import Database
from database.exceptions import AppError

DEFAULT_SOILS = ("Loam", "Clay", "Sandy", "Silty", "Laterite")


def clean_text(value, required: bool = False, label: str = "This field"):
    """Trim ALL whitespace (spaces, tabs, newlines). SQL btrim only removes spaces, so '\t\n' used to slip through.
    Returns None for blank optional text; raises AppError for blank required text."""
    text = (value or "").strip()
    if not text:
        if required:
            raise AppError(f"{label} is required.")
        return None
    return text


def like_pattern(term: str) -> str:
    """Turn user text into a safe ILIKE pattern (escapes % _ and backslash)."""
    escaped = term.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class RegistryRepository:
    def __init__(self, db: Database):
        self.db = db

    # ------------------------------------------------------------------ farmers
    def list_farmers(self, term: str = "", include_inactive: bool = False) -> list:
        return self.db.fetch_all(
            """
            SELECT f.farmer_id, f.farmer_name, f.is_active,
                   COUNT(fm.farm_id) FILTER (WHERE fm.is_active) AS active_farms
            FROM farmers f
            LEFT JOIN farms fm ON fm.farmer_id = f.farmer_id
            WHERE (%s OR f.is_active) AND f.farmer_name ILIKE %s
            GROUP BY f.farmer_id, f.farmer_name, f.is_active
            ORDER BY lower(f.farmer_name), f.farmer_id
            """,
            (include_inactive, like_pattern(term)),
        )

    def similar_farmers(self, name: str, exclude_id=None) -> list:
        return self.db.fetch_all(
            """
            SELECT farmer_id, farmer_name, is_active FROM farmers
            WHERE lower(btrim(farmer_name)) = lower(btrim(%s))
              AND (%s IS NULL OR farmer_id <> %s)
            """,
            (name, exclude_id, exclude_id),
        )

    def create_farmer(self, name: str) -> int:
        name = clean_text(name, True, "The farmer name")
        with self.db.transaction() as cur:
            cur.execute("INSERT INTO farmers (farmer_name) VALUES (btrim(%s)) RETURNING farmer_id", (name,))
            return cur.fetchone()["farmer_id"]

    def rename_farmer(self, farmer_id: int, name: str) -> None:
        name = clean_text(name, True, "The farmer name")
        with self.db.transaction() as cur:
            cur.execute("UPDATE farmers SET farmer_name = btrim(%s) WHERE farmer_id = %s", (name, farmer_id))

    def set_farmer_active(self, farmer_id: int, active: bool) -> None:
        with self.db.transaction() as cur:
            cur.execute("UPDATE farmers SET is_active = %s WHERE farmer_id = %s", (active, farmer_id))

    # -------------------------------------------------------------------- farms
    def list_farms(self, term: str = "", include_inactive: bool = False) -> list:
        pattern = like_pattern(term)
        return self.db.fetch_all(
            """
            SELECT fm.farm_id, fm.farm_name, fm.farmer_id, f.farmer_name, fm.is_active,
                   COUNT(p.plot_id) FILTER (WHERE p.is_active) AS active_plots
            FROM farms fm
            JOIN farmers f ON f.farmer_id = fm.farmer_id
            LEFT JOIN plots p ON p.farm_id = fm.farm_id
            WHERE (%s OR fm.is_active)
              AND (fm.farm_name ILIKE %s OR f.farmer_name ILIKE %s)
            GROUP BY fm.farm_id, fm.farm_name, fm.farmer_id, f.farmer_name, fm.is_active
            ORDER BY lower(fm.farm_name), fm.farm_id
            """,
            (include_inactive, pattern, pattern),
        )

    def farmer_options(self, include_id=None) -> list:
        """Active farmers (plus the currently selected one even if inactive)."""
        return self.db.fetch_all(
            """
            SELECT farmer_id, farmer_name FROM farmers
            WHERE is_active OR farmer_id = %s
            ORDER BY lower(farmer_name), farmer_id
            """,
            (include_id,),
        )

    def similar_farms(self, farmer_id: int, name: str, exclude_id=None) -> list:
        return self.db.fetch_all(
            """
            SELECT farm_id, farm_name FROM farms
            WHERE farmer_id = %s AND lower(btrim(farm_name)) = lower(btrim(%s))
              AND (%s IS NULL OR farm_id <> %s)
            """,
            (farmer_id, name, exclude_id, exclude_id),
        )

    def create_farm(self, farmer_id: int, name: str) -> int:
        name = clean_text(name, True, "The farm name")
        with self.db.transaction() as cur:
            cur.execute("INSERT INTO farms (farmer_id, farm_name) VALUES (%s, btrim(%s)) RETURNING farm_id",
                        (farmer_id, name))
            return cur.fetchone()["farm_id"]

    def update_farm(self, farm_id: int, farmer_id: int, name: str) -> None:
        name = clean_text(name, True, "The farm name")
        with self.db.transaction() as cur:
            cur.execute("UPDATE farms SET farmer_id = %s, farm_name = btrim(%s) WHERE farm_id = %s",
                        (farmer_id, name, farm_id))

    def set_farm_active(self, farm_id: int, active: bool) -> None:
        with self.db.transaction() as cur:
            cur.execute("UPDATE farms SET is_active = %s WHERE farm_id = %s", (active, farm_id))

    # -------------------------------------------------------------------- plots
    def list_plots(self, term: str = "", include_inactive: bool = False) -> list:
        pattern = like_pattern(term)
        return self.db.fetch_all(
            """
            SELECT p.plot_id, p.plot_name, p.farm_id, fm.farm_name, f.farmer_name,
                   p.district_id, d.district_name, p.locality, p.plot_area_ha,
                   p.primary_soil_type, p.is_active,
                   (SELECT COUNT(*) FROM production_cycles pc WHERE pc.plot_id = p.plot_id) AS cycles
            FROM plots p
            JOIN farms fm ON fm.farm_id = p.farm_id
            JOIN farmers f ON f.farmer_id = fm.farmer_id
            JOIN districts d ON d.district_id = p.district_id
            WHERE (%s OR p.is_active)
              AND (p.plot_name ILIKE %s OR fm.farm_name ILIKE %s OR f.farmer_name ILIKE %s
                   OR d.district_name ILIKE %s OR p.locality ILIKE %s)
            ORDER BY lower(fm.farm_name), lower(p.plot_name), p.plot_id
            """,
            (include_inactive, pattern, pattern, pattern, pattern, pattern),
        )

    def farm_options(self, include_id=None) -> list:
        return self.db.fetch_all(
            """
            SELECT fm.farm_id, fm.farm_name, f.farmer_name
            FROM farms fm JOIN farmers f ON f.farmer_id = fm.farmer_id
            WHERE fm.is_active OR fm.farm_id = %s
            ORDER BY lower(fm.farm_name), fm.farm_id
            """,
            (include_id,),
        )

    def district_options(self) -> list:
        return self.db.fetch_all(
            "SELECT district_id, district_name FROM districts WHERE is_active ORDER BY district_name")

    def soil_options(self) -> list:
        used = [r["primary_soil_type"] for r in self.db.fetch_all(
            "SELECT DISTINCT primary_soil_type FROM plots WHERE primary_soil_type IS NOT NULL")]
        return sorted(set(DEFAULT_SOILS) | set(used))

    def similar_plots(self, farm_id: int, name: str, exclude_id=None) -> list:
        return self.db.fetch_all(
            """
            SELECT plot_id, plot_name FROM plots
            WHERE farm_id = %s AND lower(btrim(plot_name)) = lower(btrim(%s))
              AND (%s IS NULL OR plot_id <> %s)
            """,
            (farm_id, name, exclude_id, exclude_id),
        )

    def create_plot(self, farm_id, district_id, name, locality, area_ha, soil) -> int:
        name = clean_text(name, True, "The plot name")
        locality, soil = clean_text(locality), clean_text(soil)
        with self.db.transaction() as cur:
            cur.execute(
                """INSERT INTO plots (farm_id, district_id, plot_name, locality, plot_area_ha, primary_soil_type)
                   VALUES (%s, %s, btrim(%s), NULLIF(btrim(%s), ''), %s, NULLIF(btrim(%s), ''))
                   RETURNING plot_id""",
                (farm_id, district_id, name, locality, area_ha, soil))
            return cur.fetchone()["plot_id"]

    def update_plot(self, plot_id, farm_id, district_id, name, locality, area_ha, soil) -> None:
        name = clean_text(name, True, "The plot name")
        locality, soil = clean_text(locality), clean_text(soil)
        with self.db.transaction() as cur:
            cur.execute(
                """UPDATE plots SET farm_id = %s, district_id = %s, plot_name = btrim(%s),
                          locality = NULLIF(btrim(%s), ''), plot_area_ha = %s,
                          primary_soil_type = NULLIF(btrim(%s), '')
                   WHERE plot_id = %s""",
                (farm_id, district_id, name, locality, area_ha, soil, plot_id))

    def set_plot_active(self, plot_id: int, active: bool) -> None:
        """Deactivating is always allowed. Reactivating needs an ACTIVE parent farm (Stage 8.5 rule):
        an active plot under an inactive farm would reappear in pick-lists while its farm is hidden."""
        with self.db.transaction() as cur:
            if active:
                # FOR SHARE keeps the farm row from being deactivated by someone else until we commit.
                cur.execute(
                    """SELECT fm.farm_name, fm.is_active AS farm_active
                       FROM plots p JOIN farms fm ON fm.farm_id = p.farm_id
                       WHERE p.plot_id = %s FOR SHARE OF fm""", (plot_id,))
                parent = cur.fetchone()
                if parent is None:
                    raise AppError("That plot no longer exists. Refresh the list.")
                if not parent["farm_active"]:
                    raise AppError(f"This plot belongs to the inactive farm \"{parent['farm_name']}\". "
                                   "Reactivate the farm first, then reactivate the plot.")
            cur.execute("UPDATE plots SET is_active = %s WHERE plot_id = %s", (active, plot_id))

    # ---------------------------------------------------------------- dashboard
    def dashboard_stats(self) -> dict:
        """Live counts. Yield = total harvested tonnes / total ACTUAL harvested area (approved rule)."""
        return self.db.fetch_one(
            """
            SELECT
              (SELECT COUNT(*) FROM farmers WHERE is_active)            AS farmers,
              (SELECT COUNT(*) FROM farms   WHERE is_active)            AS farms,
              (SELECT COUNT(*) FROM plots   WHERE is_active)            AS plots,
              (SELECT COUNT(*) FROM production_cycles)                  AS cycles,
              (SELECT COUNT(*) FROM crop_plantings)                     AS plantings,
              (SELECT COUNT(*) FROM v_crop_planting_status
                 WHERE harvest_status = 'NOT HARVESTED')                AS pending,
              (SELECT COUNT(*) FROM production_records)                 AS harvests,
              (SELECT COALESCE(SUM(harvested_production_kg), 0) FROM production_records) AS production_kg,
              (SELECT (SUM(harvested_production_kg) / 1000.0) / NULLIF(SUM(actual_harvested_area_ha), 0)
                 FROM production_records)                               AS weighted_yield_t_ha
            """)
