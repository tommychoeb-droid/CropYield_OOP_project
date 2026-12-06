"""Harvests: every planting with its status. Harvests are saved through the stored procedure sp_record_harvest."""
from __future__ import annotations

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (QButtonGroup, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget)

from ui.common import confirm, make_table, run_safely, set_cell, show_info
from ui.dialogs import HarvestForm


def _fmt(value, places=2):
    return "-" if value is None else f"{float(value):,.{places}f}"


class HarvestPage(QWidget):
    HEADERS = ("Farmer", "Farm", "Crop (variety)", "District", "Planted", "Planted (ha)", "Status",
               "Harvested", "Production (kg)", "Yield (t/ha)")
    FILTERS = (("ALL", "All plantings"), ("PENDING", "Awaiting harvest"), ("DONE", "Harvested"))

    def __init__(self, repo):
        super().__init__()
        self.setObjectName("page")
        self.repo = repo
        self.rows: list = []
        self.status = "ALL"

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 20)
        root.setSpacing(10)
        title = QLabel("Harvests and production")
        title.setObjectName("pageTitle")
        sub = QLabel("No production record means NOT HARVESTED. A record of zero kilograms is a completed harvest "
                     "with zero production. The two are never mixed up.")
        sub.setObjectName("pageSub")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        bar = QHBoxLayout()
        bar.setSpacing(0)
        group = QButtonGroup(self)
        group.setExclusive(True)
        for key, label in self.FILTERS:
            b = QPushButton(label)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setChecked(key == "ALL")
            group.addButton(b)
            b.clicked.connect(lambda _c, k=key: self._set_status(k))
            bar.addWidget(b)
        bar.addSpacing(14)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search farmer, farm, crop, district or plot...")
        self.search.setClearButtonEnabled(True)
        self.record_btn = QPushButton("Record harvest")
        self.record_btn.setObjectName("primary")
        bar.addWidget(self.search, 1)
        bar.addSpacing(10)
        bar.addWidget(self.record_btn)
        root.addLayout(bar)

        self.table = make_table(self.HEADERS, badge_columns=(6,), fit_columns=(4, 5, 7, 8, 9))
        root.addWidget(self.table, 1)
        self.empty = QLabel("")
        self.empty.setObjectName("emptyState")
        root.addWidget(self.empty)
        self.count = QLabel("")
        self.count.setObjectName("pageSub")
        root.addWidget(self.count)

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(250)
        self._debounce.timeout.connect(self.refresh)
        self.search.textChanged.connect(lambda _t: self._debounce.start())
        self.record_btn.clicked.connect(self.on_record)
        self.table.itemSelectionChanged.connect(self._sync)
        self.table.doubleClicked.connect(lambda _i: self.on_record())
        self._sync()

    def _set_status(self, key):
        self.status = key
        self.refresh()

    def selected(self):
        r = self.table.currentRow()
        return self.rows[r] if 0 <= r < len(self.rows) else None

    def _sync(self):
        self.record_btn.setEnabled(self.selected() is not None)

    def refresh(self):
        ok, rows = run_safely(self, lambda: self.repo.list_harvest_rows(self.status, self.search.text()),
                              "Could not load harvests")
        if not ok:
            return
        self.rows = rows
        t = self.table
        t.setRowCount(0)
        for row in rows:
            r = t.rowCount()
            t.insertRow(r)
            hd = row["harvest_date"]
            values = (row["farmer_name"], row["farm_name"], f"{row['crop_name']} ({row['variety_name']})",
                      row["district_name"], f"{row['planting_date']:%d %b %Y}",
                      _fmt(row["planted_area_ha"], 3), row["harvest_status"],
                      f"{hd:%d %b %Y}" if hd else "-",
                      _fmt(row["harvested_production_kg"], 2), _fmt(row["actual_yield_t_ha"], 4))
            for c, v in enumerate(values):
                set_cell(t, r, c, v, right=c in (5, 8, 9))
        searching = bool(self.search.text().strip())
        self.empty.setText("" if rows else ("No plantings match your search." if searching else
                           "Nothing here yet. Add plantings on the Cycles page first."
                           if self.status == "ALL" else "No plantings in this view."))
        t.setVisible(bool(rows))
        self.count.setText(f"{len(rows)} planting(s) shown")
        self._sync()

    def on_record(self):
        row = self.selected()
        if row is None:
            return
        done = row["harvest_status"] != "NOT HARVESTED"
        form = HarvestForm(self, row)
        if done:
            form.hint.setText("This planting already has a harvest record. Saving will be refused by the database "
                              "(one production record per planting).")
        if form.exec() != QDialog.DialogCode.Accepted:
            return
        harvest_date, area, kg, notes = form.values()
        if kg == 0 and not confirm(self, "You entered 0 kg.\n\nThis records a COMPLETED harvest with zero "
                                         "production (yield 0). It is different from \"not harvested\".\n\n"
                                         "Save it?", "Zero production"):
            return
        ok, notices = run_safely(self, lambda: self.repo.record_harvest(row["planting_id"], harvest_date, area, kg, notes),
                                 "Harvest not saved")
        if not ok:
            return
        result = self.repo.planting_status(row["planting_id"]) or {}
        yld = result.get("actual_yield_t_ha")
        show_info(self, f"Harvest saved for {row['crop_name']} ({row['farm_name']}).\n\n"
                        f"Status: {result.get('harvest_status', '-')}\n"
                        f"Actual yield: {'-' if yld is None else f'{float(yld):.4f} t/ha'}\n\n"
                        f"Database message: {notices[0] if notices else 'OK'}", "Harvest recorded")
        self.refresh()
