"""Dashboard: one hero metric, supporting KPIs and charts - all read live from PostgreSQL."""
from __future__ import annotations

from datetime import datetime

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from ui import theme
from ui.common import run_safely
from ui.widgets import BarChart, DonutChart, HeroCard, Panel, StatCard, make_icon


class ActivityList(QWidget):
    """'Recent harvests' feed from production_records."""

    def __init__(self):
        super().__init__()
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 4, 0, 0)
        self.lay.setSpacing(6)

    def set_rows(self, rows) -> None:
        while self.lay.count():
            item = self.lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if not rows:
            empty = QLabel("No harvests recorded yet.")
            empty.setObjectName("pageSub")
            self.lay.addWidget(empty)
            return
        for r in rows:
            zero = r["harvest_status"] == "HARVESTED - ZERO PRODUCTION"
            tonnes = float(r["harvested_production_kg"]) / 1000
            headline = f"{r['crop_name']}: " + ("zero production" if zero else f"{tonnes:,.2f} t")
            yld = "" if r["actual_yield_t_ha"] is None else f"  |  {float(r['actual_yield_t_ha']):.2f} t/ha"
            line1 = QLabel(f"<b>{headline}</b>{yld}")
            line1.setTextFormat(Qt.TextFormat.RichText)
            line2 = QLabel(f"{r['farmer_name']}, {r['farm_name']}  -  {r['harvest_date']:%d %b %Y}")
            line2.setObjectName("pageSub")
            box = QWidget()
            box.setFixedHeight(44)
            col = QVBoxLayout(box)
            col.setContentsMargins(0, 2, 0, 2)
            col.setSpacing(0)
            col.addWidget(line1)
            col.addWidget(line2)
            self.lay.addWidget(box)
        self.lay.addStretch()
        self.setMinimumHeight(len(rows) * 50 + 8)


class DashboardPage(QWidget):
    def __init__(self, repo):
        super().__init__()
        self.setObjectName("page")
        self.repo = repo

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("scrollBody")
        scroll.setWidget(body)
        outer.addWidget(scroll)
        root = QVBoxLayout(body)
        root.setContentsMargins(28, 22, 28, 28)
        root.setSpacing(16)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(0)
        t = QLabel("Dashboard")
        t.setObjectName("pageTitle")
        self.updated = QLabel("Live figures read from the database")
        self.updated.setObjectName("pageSub")
        titles.addWidget(t)
        titles.addWidget(self.updated)
        head.addLayout(titles, 1)
        self.refresh_btn = QPushButton(" Refresh")
        self.refresh_btn.setIcon(make_icon("refresh", theme.GREEN_DARK, 18))
        self.refresh_btn.clicked.connect(self.refresh)
        head.addWidget(self.refresh_btn, 0, Qt.AlignmentFlag.AlignBottom)
        root.addLayout(head)

        self.banner = QLabel("Demonstration data is loaded. Farms marked \"(Demo)\" are sample records created "
                             "for this presentation, not real field data.")
        self.banner.setObjectName("banner")
        self.banner.setWordWrap(True)
        self.banner.hide()
        root.addWidget(self.banner)

        # ---- hero + 4 KPIs
        top = QGridLayout()
        top.setSpacing(14)
        self.hero = HeroCard()
        top.addWidget(self.hero, 0, 0, 2, 1)
        self.k_prod = StatCard("Harvested production (tonnes)", "harvest")
        self.k_area = StatCard("Actual harvested area (ha)", "plots")
        self.k_pending = StatCard("Plantings awaiting harvest", "cycles")
        self.k_done = StatCard("Completed harvests", "reports")
        top.addWidget(self.k_prod, 0, 1)
        top.addWidget(self.k_area, 0, 2)
        top.addWidget(self.k_pending, 1, 1)
        top.addWidget(self.k_done, 1, 2)
        top.setColumnStretch(0, 3)
        top.setColumnStretch(1, 2)
        top.setColumnStretch(2, 2)
        root.addLayout(top)

        # ---- registry strip
        strip = QHBoxLayout()
        strip.setSpacing(14)
        self.m_farmers = StatCard("Active farmers", "farmers")
        self.m_farms = StatCard("Active farms", "farms")
        self.m_plots = StatCard("Active plots", "plots")
        self.m_cycles = StatCard("Production cycles", "cycles")
        self.m_plantings = StatCard("Crop plantings", "dashboard")
        for w in (self.m_farmers, self.m_farms, self.m_plots, self.m_cycles, self.m_plantings):
            strip.addWidget(w)
        root.addLayout(strip)

        # ---- charts
        grid = QGridLayout()
        grid.setSpacing(14)
        self.donut = DonutChart()
        p1 = Panel("Harvest progress", "Every planting is in exactly one state.")
        p1.set_body(self.donut)
        self.activity = ActivityList()
        p2 = Panel("Recent harvests", "Newest records first.")
        p2.set_body(self.activity)
        self.crop_chart = BarChart("t", 1, "No harvests yet")
        p3 = Panel("Production by crop", "Total harvested tonnes.")
        p3.set_body(self.crop_chart)
        self.yield_chart = BarChart("t/ha", 2, "No harvests yet")
        p4 = Panel("Actual yield by crop", "Harvested tonnes / actual harvested hectares.")
        p4.set_body(self.yield_chart)
        self.district_chart = BarChart("t", 1, "No harvests yet")
        p5 = Panel("Production by district", "Total harvested tonnes.")
        p5.set_body(self.district_chart)
        self.season_chart = BarChart("t", 1, "No harvests yet")
        p6 = Panel("Production by season", "Total harvested tonnes.")
        p6.set_body(self.season_chart)
        for i, panel in enumerate((p1, p2, p3, p4, p5, p6)):
            grid.addWidget(panel, i // 2, i % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        root.addLayout(grid)

        note = QLabel("Yield = harvested tonnes / actual harvested area. A planting with no production record is "
                      "\"awaiting harvest\" and is excluded from yield. A completed harvest of zero kilograms is "
                      "counted as harvested, with a yield of zero.")
        note.setObjectName("pageSub")
        note.setWordWrap(True)
        root.addWidget(note)

    def refresh(self):
        ok, data = run_safely(self, self.repo.dashboard_bundle, "Could not load dashboard")
        if not ok or not data:
            return
        k = data["kpi"]
        y = k["weighted_yield_t_ha"]
        tonnes = float(k["production_kg"]) / 1000
        area = float(k["harvested_area_ha"])
        self.hero.set_values("-" if y is None else f"{float(y):.2f}",
                             "Total harvested tonnes divided by total actual harvested area. "
                             + (f"{tonnes:,.2f} t over {area:,.2f} ha." if y is not None
                                else "No harvests recorded yet."))
        self.k_prod.set_value(f"{tonnes:,.2f}")
        self.k_area.set_value(f"{area:,.2f}")
        self.k_pending.set_value(f"{k['pending']:,}")
        self.k_done.set_value(f"{k['harvested'] + k['zero_production']:,}")
        self.m_farmers.set_value(f"{k['farmers']:,}")
        self.m_farms.set_value(f"{k['farms']:,}")
        self.m_plots.set_value(f"{k['plots']:,}")
        self.m_cycles.set_value(f"{k['cycles']:,}")
        self.m_plantings.set_value(f"{k['plantings']:,}")
        self.banner.setVisible(False)   # banner switched off by request; the "(Demo)" data itself is unchanged

        segs = [("Harvested", k["harvested"], theme.GREEN),
                ("Awaiting harvest", k["pending"], theme.AMBER),
                ("Zero production", k["zero_production"], theme.SLATE)]
        total = k["plantings"]
        done = k["harvested"] + k["zero_production"]
        self.donut.set_data(segs, f"{done}/{total}" if total else "0", "harvested")
        self.activity.set_rows(data["recent"])
        self.crop_chart.set_data([(r["label"], r["tonnes"]) for r in data["by_crop"]])
        self.yield_chart.set_data([(r["label"], r["yield_t_ha"]) for r in data["by_crop"]])
        self.district_chart.set_data([(r["label"], r["tonnes"]) for r in data["by_district"]])
        self.season_chart.set_data([(r["label"], r["tonnes"]) for r in data["by_season"]])
        self.updated.setText(f"Live figures read from the database  |  updated {datetime.now():%H:%M:%S}")
