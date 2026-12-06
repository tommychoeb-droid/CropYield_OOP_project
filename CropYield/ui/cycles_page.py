"""Production cycles (top) and the crop plantings inside the selected cycle (bottom)."""
from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSplitter, QVBoxLayout, QWidget)

from ui.common import make_table, run_safely, set_cell, show_info
from ui.dialogs import CycleForm, PlantingForm


def _fmt(value, places=2, unit=""):
    return "-" if value is None else f"{float(value):,.{places}f}{unit}"


class CyclesPage(QWidget):
    CYCLE_HEADERS = ("ID", "Farm", "Plot", "Farmer", "District", "Season", "Start", "End", "Rain (mm)",
                     "Plantings", "Awaiting", "Status")
    PLANTING_HEADERS = ("Crop", "Variety", "Planted", "Area (ha)", "Expected (t/ha)", "Water", "System",
                        "Harvest status", "Actual yield (t/ha)")

    def __init__(self, repo):
        super().__init__()
        self.setObjectName("page")
        self.repo = repo
        self.cycles: list = []
        self.plantings: list = []

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 20)
        root.setSpacing(10)
        title = QLabel("Production cycles and plantings")
        title.setObjectName("pageTitle")
        sub = QLabel("A plot can have several cycles, and a cycle can hold several crops (intercropping). "
                     "Select a cycle to see and add its plantings.")
        sub.setObjectName("pageSub")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by farm, plot, farmer, district or season...")
        self.search.setClearButtonEnabled(True)
        self.add_cycle = QPushButton("Add cycle")
        self.add_cycle.setObjectName("primary")
        self.edit_cycle = QPushButton("Edit cycle")
        bar.addWidget(self.search, 1)
        bar.addWidget(self.add_cycle)
        bar.addWidget(self.edit_cycle)
        root.addLayout(bar)

        split = QSplitter(Qt.Orientation.Vertical)
        self.cycle_table = make_table(self.CYCLE_HEADERS, badge_columns=(11,), fit_columns=(0, 6, 7, 8, 9, 10))
        split.addWidget(self.cycle_table)

        lower = QWidget()
        low = QVBoxLayout(lower)
        low.setContentsMargins(0, 6, 0, 0)
        low.setSpacing(8)
        head = QHBoxLayout()
        self.planting_title = QLabel("Plantings")
        self.planting_title.setObjectName("sectionTitle")
        self.add_planting = QPushButton("Add planting")
        self.add_planting.setObjectName("primary")
        self.edit_planting = QPushButton("Edit planting")
        head.addWidget(self.planting_title, 1)
        head.addWidget(self.add_planting)
        head.addWidget(self.edit_planting)
        low.addLayout(head)
        self.planting_table = make_table(self.PLANTING_HEADERS, badge_columns=(7,), fit_columns=(2, 3, 4, 5, 6, 8))
        low.addWidget(self.planting_table, 1)
        self.planting_hint = QLabel("")
        self.planting_hint.setObjectName("pageSub")
        low.addWidget(self.planting_hint)
        split.addWidget(lower)
        split.setSizes([300, 280])
        root.addWidget(split, 1)
        self.count = QLabel("")
        self.count.setObjectName("pageSub")
        root.addWidget(self.count)

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(250)
        self._debounce.timeout.connect(self.refresh)
        self.search.textChanged.connect(lambda _t: self._debounce.start())
        self.add_cycle.clicked.connect(self.on_add_cycle)
        self.edit_cycle.clicked.connect(self.on_edit_cycle)
        self.add_planting.clicked.connect(self.on_add_planting)
        self.edit_planting.clicked.connect(self.on_edit_planting)
        self.cycle_table.itemSelectionChanged.connect(self._on_cycle_selected)
        self.cycle_table.doubleClicked.connect(lambda _i: self.on_edit_cycle())
        self.planting_table.itemSelectionChanged.connect(self._sync)
        self.planting_table.doubleClicked.connect(lambda _i: self.on_edit_planting())
        self._sync()

    # ------------------------------------------------------------------ helpers
    def selected_cycle(self):
        r = self.cycle_table.currentRow()
        return self.cycles[r] if 0 <= r < len(self.cycles) else None

    def selected_planting(self):
        r = self.planting_table.currentRow()
        return self.plantings[r] if 0 <= r < len(self.plantings) else None

    def _sync(self):
        has_cycle = self.selected_cycle() is not None
        self.edit_cycle.setEnabled(has_cycle)
        self.add_planting.setEnabled(has_cycle)
        self.edit_planting.setEnabled(self.selected_planting() is not None)

    # ------------------------------------------------------------------ loading
    def refresh(self, select_cycle_id=None):
        keep = select_cycle_id if isinstance(select_cycle_id, int) else (
            self.selected_cycle()["cycle_id"] if self.selected_cycle() else None)
        ok, rows = run_safely(self, lambda: self.repo.list_cycles(self.search.text()), "Could not load cycles")
        if not ok:
            return
        self.cycles = rows
        t = self.cycle_table
        t.blockSignals(True)
        t.setRowCount(0)
        for row in rows:
            r = t.rowCount()
            t.insertRow(r)
            season = f"{row['season_name']} {row['season_year']}"
            end = row["cycle_end_date"]
            values = (row["cycle_id"], row["farm_name"], row["plot_name"], row["farmer_name"], row["district_name"],
                      season, f"{row['cycle_start_date']:%d %b %Y}", f"{end:%d %b %Y}" if end else "-",
                      _fmt(row["rainfall_mm"], 1), row["plantings"], row["pending"],
                      "Open" if end is None else "Closed")
            for c, v in enumerate(values):
                set_cell(t, r, c, v, right=c in (0, 8, 9, 10))
        t.blockSignals(False)
        self.count.setText(f"{len(rows)} cycle(s) shown")
        target = next((i for i, c in enumerate(rows) if c["cycle_id"] == keep), 0 if rows else -1)
        if target >= 0:
            t.selectRow(target)
        self._on_cycle_selected()

    def _on_cycle_selected(self):
        cycle = self.selected_cycle()
        self.plantings = []
        self.planting_table.setRowCount(0)
        if cycle is None:
            self.planting_title.setText("Plantings")
            self.planting_hint.setText("Select a cycle above, or add one to begin.")
            self._sync()
            return
        self.planting_title.setText(f"Plantings in cycle {cycle['cycle_id']}  -  {cycle['farm_name']}, "
                                    f"{cycle['plot_name']}  ({cycle['season_name']} {cycle['season_year']})")
        self._load_plantings()
        self._sync()

    def _load_plantings(self, keep_id=None):
        cycle = self.selected_cycle()
        if cycle is None:
            return
        ok, rows = run_safely(self, lambda: self.repo.list_plantings(cycle["cycle_id"]), "Could not load plantings")
        if not ok:
            return
        self.plantings = rows
        t = self.planting_table
        t.setRowCount(0)
        for row in rows:
            r = t.rowCount()
            t.insertRow(r)
            values = (row["crop_name"], row["variety_name"], f"{row['planting_date']:%d %b %Y}",
                      _fmt(row["planted_area_ha"], 3), _fmt(row["expected_yield_t_ha"], 2),
                      row["water_management"], row["production_system"], row["harvest_status"],
                      _fmt(row["actual_yield_t_ha"], 4))
            for c, v in enumerate(values):
                set_cell(t, r, c, v, right=c in (3, 4, 8))
        self.planting_hint.setText(
            "No plantings in this cycle yet. Click \"Add planting\"." if not rows else
            "Harvests are recorded on the Harvests page. Planted area is not the same as harvested area.")
        if rows:
            t.selectRow(next((i for i, p in enumerate(rows) if p["planting_id"] == keep_id), 0))

    # ------------------------------------------------------------------ actions
    def on_add_cycle(self):
        ok, data = run_safely(self, lambda: (self.repo.plot_options(), self.repo.season_options()))
        if not ok:
            return
        plots, seasons = data
        if not plots:
            show_info(self, "Add a farmer, farm and plot first. A cycle belongs to a plot.", "No plots available")
            return
        form = CycleForm(self, self.repo, plots, seasons)
        if form.exec() != QDialog.DialogCode.Accepted:
            return
        ok, new_id = run_safely(self, lambda: self.repo.create_cycle(*form.values()))
        if ok:
            self.refresh(new_id)

    def on_edit_cycle(self):
        cycle = self.selected_cycle()
        if cycle is None:
            return
        ok, data = run_safely(self, lambda: (self.repo.plot_options(), self.repo.season_options()))
        if not ok:
            return
        plots, seasons = data
        form = CycleForm(self, self.repo, plots, seasons, cycle)
        if form.exec() != QDialog.DialogCode.Accepted:
            return
        ok, _ = run_safely(self, lambda: self.repo.update_cycle(cycle["cycle_id"], *form.values()))
        if ok:
            self.refresh(cycle["cycle_id"])

    def on_add_planting(self):
        cycle = self.selected_cycle()
        if cycle is None:
            return
        ok, crops = run_safely(self, self.repo.crop_options)
        if not ok:
            return
        if not crops:
            show_info(self, "No crops exist yet. Crops are reference data and must be added in the database first.",
                      "No crops available")
            return
        form = PlantingForm(self, self.repo, cycle)
        if form.exec() != QDialog.DialogCode.Accepted:
            return
        ok, new_id = run_safely(self, lambda: self.repo.create_planting(cycle["cycle_id"], *form.values()))
        if ok:
            self.refresh(cycle["cycle_id"])
            self._load_plantings(new_id)

    def on_edit_planting(self):
        cycle, planting = self.selected_cycle(), self.selected_planting()
        if cycle is None or planting is None:
            return
        form = PlantingForm(self, self.repo, cycle, planting)
        if form.exec() != QDialog.DialogCode.Accepted:
            return
        ok, _ = run_safely(self, lambda: self.repo.update_planting(planting["planting_id"], *form.values()))
        if ok:
            self.refresh(cycle["cycle_id"])
