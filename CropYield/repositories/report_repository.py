"""Reports and filters (Stage 8.9). READ-ONLY: this module never writes to the database.

Rules followed here (all explainable in the presentation):
* data comes from the EXISTING reporting views - the views are not modified;
* reporting policy "Option A": production from inactive farms, plots and farmers stays in every report;
* NOT HARVESTED (no production record) and HARVESTED - ZERO PRODUCTION stay different: an unharvested planting
  has an EMPTY yield, a zero-kilogram harvest has a yield of 0;
* actual yield always comes from ACTUAL harvested area; grouped yield = total tonnes / total actual area
  (never an average of yields);
* every user value is passed as a %s parameter. The only text placed inside SQL are table/column names and
  fixed fragments taken from the whitelists below - never anything the user typed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from database.connection import Database
from database.exceptions import AppError

LABELS = {
    "planting_id": "Planting ID", "production_id": "Harvest ID", "cycle_id": "Cycle ID",
    "farmer_name": "Farmer", "farm_name": "Farm", "plot_name": "Plot", "district_name": "District",
    "crop_name": "Crop", "variety_name": "Variety", "season_name": "Season", "season_year": "Year",
    "planting_date": "Planting date", "harvest_date": "Harvest date", "planted_area_ha": "Planted area (ha)",
    "harvest_status": "Harvest status", "harvested_production_kg": "Production (kg)",
    "actual_harvested_area_ha": "Harvested area (ha)", "actual_yield_t_ha": "Actual yield (t/ha)",
    "harvests": "Harvests", "tonnes": "Production (t)", "harvested_area_ha": "Harvested area (ha)",
    "weighted_yield_t_ha": "Weighted yield (t/ha)", "expected_yield_t_ha": "Expected yield (t/ha)",
    "difference_t_ha": "Actual minus expected (t/ha)",
}
STATUSES = ("NOT HARVESTED", "HARVESTED", "HARVESTED - ZERO PRODUCTION")


def label_for(key: str) -> str:
    return LABELS.get(key, key.replace("_", " ").strip().capitalize())


def _like(term: str) -> str:
    escaped = term.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# filter name -> (SQL fragment, how many parameters, value converter). Fragments use only fixed column names.
_FILTERS = {
    "crop": ("crop_name = %s", lambda v: [v]),
    "district": ("district_name = %s", lambda v: [v]),
    "farmer": ("farmer_name = %s", lambda v: [v]),
    "farm": ("farm_name = %s", lambda v: [v]),
    "status": ("harvest_status = %s", lambda v: [v]),
    "season_name": ("season_name = %s", lambda v: [v]),
    "season_year": ("season_year = %s", lambda v: [int(v)]),
    "term": ("(farmer_name ILIKE %s OR farm_name ILIKE %s OR crop_name ILIKE %s OR district_name ILIKE %s)",
             lambda v: [_like(v)] * 4),
}
_AGG_BASE = ("FROM v_actual_yield_by_planting")
_AGG_SELECT = ("COUNT(*) AS harvests, SUM(harvested_production_kg) / 1000.0 AS tonnes, "
               "SUM(actual_harvested_area_ha) AS harvested_area_ha, "
               "(SUM(harvested_production_kg) / 1000.0) / NULLIF(SUM(actual_harvested_area_ha), 0) AS weighted_yield_t_ha")

_COMMON = ("crop", "district", "farmer", "farm", "term")
_SEASONAL = ("crop", "district", "season_name", "season_year", "farmer", "farm", "term")
_EXPECTED_SELECT = ("SELECT v.planting_id, v.farmer_name, v.farm_name, v.crop_name, v.season_name, v.season_year, v.harvest_date, "
                    "cp.expected_yield_t_ha, v.actual_yield_t_ha, (v.actual_yield_t_ha - cp.expected_yield_t_ha) AS difference_t_ha "
                    "FROM v_actual_yield_by_planting v JOIN crop_plantings cp ON cp.planting_id = v.planting_id")

REPORTS = {
    "harvest_status": dict(
        title="Harvest status by planting", select="SELECT * FROM v_crop_planting_status",
        date_column="planting_date", order="ORDER BY farmer_name, farm_name, planting_date, planting_id",
        filters=_COMMON + ("status",)),
    "pending_harvests": dict(
        title="Pending harvests (plantings not yet harvested)", select="SELECT * FROM v_crop_planting_status",
        base=["harvest_status = 'NOT HARVESTED'"],
        date_column="planting_date", order="ORDER BY farmer_name, farm_name, planting_date, planting_id",
        filters=_COMMON),
    "actual_yield": dict(
        title="Harvest history and actual yield (harvested plantings only)", select="SELECT * FROM v_actual_yield_by_planting",
        date_column="harvest_date", order="ORDER BY harvest_date DESC, production_id DESC",
        filters=_SEASONAL),
    "expected_vs_actual": dict(
        title="Expected versus actual yield (plantings with an expected yield entered)", select=_EXPECTED_SELECT,
        base=["cp.expected_yield_t_ha IS NOT NULL"],
        date_column="harvest_date", order="ORDER BY v.harvest_date DESC, v.planting_id", filters=_SEASONAL),
    "cycle_summary": dict(
        title="Production cycle summary", select="SELECT * FROM v_production_cycle_summary", date_column=None,
        order="ORDER BY 1", filters=()),
    "yield_by_crop": dict(
        title="Production and weighted yield by crop", select=f"SELECT crop_name, {_AGG_SELECT} {_AGG_BASE}",
        group="GROUP BY crop_name", date_column="harvest_date", order="ORDER BY tonnes DESC, crop_name",
        filters=_SEASONAL),
    "highest_yielding_crops": dict(
        title="Highest-yielding crops (weighted yield, highest first)", select=f"SELECT crop_name, {_AGG_SELECT} {_AGG_BASE}",
        group="GROUP BY crop_name", date_column="harvest_date",
        order="ORDER BY weighted_yield_t_ha DESC NULLS LAST, crop_name", filters=_SEASONAL),
    "yield_by_district": dict(
        title="Production and weighted yield by district", select=f"SELECT district_name, {_AGG_SELECT} {_AGG_BASE}",
        group="GROUP BY district_name", date_column="harvest_date", order="ORDER BY tonnes DESC, district_name",
        filters=_SEASONAL),
    "yield_by_season": dict(
        title="Production and weighted yield by season",
        select=f"SELECT season_name, season_year, {_AGG_SELECT} {_AGG_BASE}",
        group="GROUP BY season_name, season_year", date_column="harvest_date",
        order="ORDER BY season_year, season_name", filters=_SEASONAL),
    "yield_by_farmer": dict(
        title="Production and weighted yield by farmer", select=f"SELECT farmer_name, {_AGG_SELECT} {_AGG_BASE}",
        group="GROUP BY farmer_name", date_column="harvest_date", order="ORDER BY tonnes DESC, farmer_name",
        filters=_SEASONAL),
    "yield_by_farm": dict(
        title="Production and weighted yield by farm", select=f"SELECT farmer_name, farm_name, {_AGG_SELECT} {_AGG_BASE}",
        group="GROUP BY farmer_name, farm_name", date_column="harvest_date",
        order="ORDER BY tonnes DESC, farmer_name, farm_name", filters=_SEASONAL),
}


@dataclass
class ReportResult:
    key: str
    title: str
    columns: list                      # [(key, label), ...] in display order
    rows: list                         # list of dicts keyed by column key
    filters: dict = field(default_factory=dict)


class ReportRepository:
    def __init__(self, db: Database):
        self.db = db

    @staticmethod
    def available_reports() -> list:
        return [(k, v["title"]) for k, v in REPORTS.items()]

    @staticmethod
    def allowed_filters(report_key: str) -> tuple:
        spec = REPORTS[report_key]
        extra = ("date_from", "date_to") if spec["date_column"] else ()
        return tuple(spec["filters"]) + extra

    def filter_options(self) -> dict:
        """Values for the filter drop-downs (from the data that exists)."""
        return dict(
            crops=[r["crop_name"] for r in self.db.fetch_all("SELECT crop_name FROM crops ORDER BY crop_name")],
            districts=[r["district_name"] for r in self.db.fetch_all("SELECT district_name FROM districts ORDER BY district_name")],
            seasons=self.db.fetch_all("SELECT DISTINCT season_name, season_year FROM seasons ORDER BY season_year DESC, season_name"),
            farmers=[r["farmer_name"] for r in self.db.fetch_all("SELECT DISTINCT farmer_name FROM farmers ORDER BY farmer_name")],
            farms=[r["farm_name"] for r in self.db.fetch_all("SELECT DISTINCT farm_name FROM farms ORDER BY farm_name")],
            statuses=list(STATUSES),
        )

    def run(self, report_key: str, filters: dict | None = None) -> ReportResult:
        if report_key not in REPORTS:
            raise AppError("That report does not exist.")
        spec = REPORTS[report_key]
        filters = {k: v for k, v in (filters or {}).items() if v not in (None, "")}
        allowed = self.allowed_filters(report_key)
        unknown = [k for k in filters if k not in allowed]
        if unknown:
            raise AppError("That filter is not available for this report.")

        clauses, params = list(spec.get("base", [])), []
        for name, value in filters.items():
            if name in ("date_from", "date_to"):
                continue
            if name == "status" and value not in STATUSES:
                raise AppError("Choose one of the listed harvest statuses.")
            if name == "season_year":
                try:
                    int(value)
                except (TypeError, ValueError):
                    raise AppError("The year must be a number.") from None
            fragment, convert = _FILTERS[name]
            clauses.append(fragment)
            params.extend(convert(value))
        d_from, d_to = filters.get("date_from"), filters.get("date_to")
        for value in (d_from, d_to):
            if value is not None and not isinstance(value, date):
                raise AppError("Dates must be real calendar dates.")
        if d_from and d_to and d_from > d_to:
            raise AppError("The 'from' date is after the 'to' date.")
        if d_from:
            clauses.append(f"{spec['date_column']} >= %s")
            params.append(d_from)
        if d_to:
            clauses.append(f"{spec['date_column']} <= %s")
            params.append(d_to)

        if report_key == "cycle_summary":
            sql = spec["select"] + " " + spec["order"]
        else:
            where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
            sql = spec["select"] + where + (" " + spec["group"] if "group" in spec else "") + " " + spec["order"]

        with self.db.transaction() as cur:
            cur.execute(sql, params or None)
            keys = [d.name for d in cur.description]
            rows = [dict(r) for r in cur.fetchall()]
        return ReportResult(report_key, spec["title"], [(k, label_for(k)) for k in keys], rows, filters)
