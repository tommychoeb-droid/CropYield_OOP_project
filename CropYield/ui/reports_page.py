"""Reports: choose a report, narrow it with filters, preview it, export to CSV or JSON. Read-only."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from PyQt6.QtCore import QDate, QTimer
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                             QFrame, QHeaderView, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from repositories.report_repository import ReportRepository
from services.export_service import export_csv, export_json
from ui.common import make_table, run_safely, set_cell, show_info

ALL = "(all)"
# filter key -> (label, options key). Season is one drop-down that sets two filters.
_COMBOS = (("crop", "Crop", "crops"), ("district", "District", "districts"), ("farmer", "Farmer", "farmers"),
           ("farm", "Farm", "farms"), ("status", "Status", "statuses"))


def _show(value) -> str:
    if value is None:
        return "-"
    if isinstance(value, (float, Decimal)):
        return f"{float(value):,.4f}".rstrip("0").rstrip(".") if float(value) != int(value) else f"{int(value):,}"
    if isinstance(value, date):
        return f"{value:%d %b %Y}"
    return str(value)


class ReportsPage(QWidget):
    MAX_PREVIEW = 1000

    def __init__(self, reports: ReportRepository):
        super().__init__()
        self.setObjectName("page")
        self.repo = reports
        self.result = None
        self._options = None

        # The whole page scrolls vertically, so on a short window or high Windows scaling nothing is squashed.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        inner.setObjectName("page")
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        root = QVBoxLayout(inner)
        root.setContentsMargins(28, 24, 28, 20)
        root.setSpacing(10)
        title = QLabel("Reports")
        title.setObjectName("pageTitle")
        sub = QLabel("Preview a report, narrow it with filters, then export it. Exports hold exactly what the preview shows. "
                     "Empty / '-' means unknown or not harvested; 0 is a real zero.")
        sub.setObjectName("pageSub")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        top = QHBoxLayout()
        top.addWidget(QLabel("Report"))
        self.report = QComboBox()
        for key, name in ReportRepository.available_reports():
            self.report.addItem(name, key)
        top.addWidget(self.report, 1)
        root.addLayout(top)

        # Each filter is one small cell (label above control) so a hidden filter hides label AND control together.
        def cell(label_text, control):
            box = QWidget()
            lay = QVBoxLayout(box)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(3)
            label = QLabel(label_text)
            lay.addWidget(label)
            lay.addWidget(control)
            return box, label

        self.combos, self.labels, self.cells = {}, {}, {}
        self.term = QLineEdit()
        self.term.setPlaceholderText("Farmer, farm, crop or district...")
        self.term.setClearButtonEnabled(True)
        self.date_from, self.date_to = self._date_box(), self._date_box()
        self.use_from, self.use_to = QCheckBox("From date"), QCheckBox("To date")
        self.use_from.toggled.connect(self.date_from.setEnabled)
        self.use_to.toggled.connect(self.date_to.setEnabled)
        order = []
        for key, label, _opt in _COMBOS + (("season", "Season", "seasons"),):
            self.combos[key] = QComboBox()
            order.append((key, cell(label, self.combos[key])[0]))
            self.cells[key] = order[-1][1]
        self.cells["term"] = cell("Search", self.term)[0]
        order.append(("term", self.cells["term"]))
        for key, check, edit in (("date_from", self.use_from, self.date_from), ("date_to", self.use_to, self.date_to)):
            box = QWidget()
            lay = QVBoxLayout(box)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(3)
            lay.addWidget(check)
            lay.addWidget(edit)
            self.cells[key] = box
            order.append((key, box))
        for control in (*self.combos.values(), self.term, self.date_from, self.date_to):
            control.setMinimumHeight(36)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)
        for i, (_k, widget) in enumerate(order):
            grid.addWidget(widget, i // 4, i % 4)
        for col in range(4):
            grid.setColumnStretch(col, 1)
        root.addLayout(grid)

        bar = QHBoxLayout()
        self.run_btn = QPushButton("Run report")
        self.run_btn.setObjectName("primary")
        self.reset_btn = QPushButton("Clear filters")
        self.csv_btn, self.json_btn = QPushButton("Export CSV"), QPushButton("Export JSON")
        for b in (self.run_btn, self.reset_btn):
            bar.addWidget(b)
        bar.addStretch()
        bar.addWidget(self.csv_btn)
        bar.addWidget(self.json_btn)
        root.addLayout(bar)

        self.table = make_table(("",))
        self.table.setMinimumHeight(320)
        root.addWidget(self.table, 1)
        self.empty = QLabel("")
        self.empty.setObjectName("emptyState")
        root.addWidget(self.empty)
        self.count = QLabel("")
        self.count.setObjectName("pageSub")
        root.addWidget(self.count)

        self.report.currentIndexChanged.connect(self._on_report_changed)
        self.run_btn.clicked.connect(self.run_report)
        self.reset_btn.clicked.connect(self.clear_filters)
        self.csv_btn.clicked.connect(lambda: self.export("csv"))
        self.json_btn.clicked.connect(lambda: self.export("json"))
        self.term.returnPressed.connect(self.run_report)
        self._apply_visibility()
        self._sync()

    @staticmethod
    def _date_box() -> QDateEdit:
        box = QDateEdit()
        box.setCalendarPopup(True)
        box.setDisplayFormat("dd MMM yyyy")
        box.setDate(QDate.currentDate())
        box.setEnabled(False)
        return box

    # ------------------------------------------------------------------ filters
    def _report_key(self) -> str:
        return self.report.currentData()

    def _apply_visibility(self):
        allowed = set(ReportRepository.allowed_filters(self._report_key()))
        flags = {k: k in allowed for k in ("crop", "district", "farmer", "farm", "status", "term", "date_from", "date_to")}
        flags["season"] = "season_name" in allowed or "season_year" in allowed
        for key, flag in flags.items():
            self.cells[key].setHidden(not flag)

    def _load_options(self):
        ok, opts = run_safely(self, self.repo.filter_options, "Could not load the filter lists")
        if not ok:
            return
        self._options = opts
        for key, _label, opt in _COMBOS:
            self._fill(self.combos[key], opts[opt])
        seasons = [(f"{s['season_name']} ({s['season_year']})", (s["season_name"], s["season_year"])) for s in opts["seasons"]]
        box = self.combos["season"]
        box.clear()
        box.addItem(ALL, None)
        for text, data in seasons:
            box.addItem(text, data)

    @staticmethod
    def _fill(box: QComboBox, values):
        keep = box.currentText()
        box.clear()
        box.addItem(ALL, None)
        for v in values:
            box.addItem(v, v)
        i = box.findText(keep)
        box.setCurrentIndex(max(i, 0))

    def _on_report_changed(self):
        self.result = None
        self.table.setRowCount(0)
        self.empty.setText("Choose filters if you want, then press Run report.")
        self.count.setText("")
        self._apply_visibility()
        self._sync()

    def clear_filters(self):
        for box in self.combos.values():
            box.setCurrentIndex(0)
        self.term.clear()
        self.use_from.setChecked(False)
        self.use_to.setChecked(False)

    def filters(self) -> dict:
        allowed = set(ReportRepository.allowed_filters(self._report_key()))
        f = {}
        for key in ("crop", "district", "farmer", "farm", "status"):
            if key in allowed and self.combos[key].currentData() is not None:
                f[key] = self.combos[key].currentData()
        season = self.combos["season"].currentData()
        if season:
            if "season_name" in allowed:
                f["season_name"] = season[0]
            if "season_year" in allowed:
                f["season_year"] = season[1]
        if "term" in allowed and self.term.text().strip():
            f["term"] = self.term.text().strip()
        if "date_from" in allowed:
            if self.use_from.isChecked():
                f["date_from"] = self.date_from.date().toPyDate()
            if self.use_to.isChecked():
                f["date_to"] = self.date_to.date().toPyDate()
        return f

    # ------------------------------------------------------------------ run / show
    def refresh(self):
        if self._options is None:
            self._load_options()
        else:   # keep lists current if records were added on other pages
            ok, opts = run_safely(self, self.repo.filter_options, "Could not load the filter lists")
            if ok:
                self._options = opts
                for key, _l, opt in _COMBOS:
                    self._fill(self.combos[key], opts[opt])

    def run_report(self):
        ok, result = run_safely(self, lambda: self.repo.run(self._report_key(), self.filters()), "Report not run")
        if not ok:
            return
        self.result = result
        t = self.table
        t.setColumnCount(len(result.columns))
        t.setHorizontalHeaderLabels([label for _k, label in result.columns])
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)   # wide reports scroll sideways
        t.horizontalHeader().setStretchLastSection(False)
        t.setRowCount(0)
        shown = result.rows[:self.MAX_PREVIEW]
        for row in shown:
            r = t.rowCount()
            t.insertRow(r)
            for c, (key, _label) in enumerate(result.columns):
                v = row[key]
                set_cell(t, r, c, _show(v), right=isinstance(v, (int, float, Decimal)) and not isinstance(v, bool))
        t.setVisible(bool(shown))
        self.empty.setText("" if result.rows else "No rows match these filters.")
        more = f" (preview shows the first {self.MAX_PREVIEW}; the export contains all of them)" if len(result.rows) > self.MAX_PREVIEW else ""
        self.count.setText(f"{len(result.rows)} row(s){more}")
        self._sync()

    def _sync(self):
        has = self.result is not None
        self.csv_btn.setEnabled(has)
        self.json_btn.setEnabled(has)

    # ------------------------------------------------------------------ export
    def export(self, kind: str):
        if self.result is None:
            return
        fn = export_csv if kind == "csv" else export_json
        from services.export_service import unique_path
        from config.settings import EXPORT_DIR
        EXPORT_DIR.mkdir(exist_ok=True)
        suggested = unique_path(EXPORT_DIR, self.result.key, "." + kind)
        chosen, _ = QFileDialog.getSaveFileName(self, f"Export {kind.upper()}", str(suggested),
                                                "CSV files (*.csv)" if kind == "csv" else "JSON files (*.json)")
        if not chosen:
            return
        ok, path = run_safely(self, lambda: fn(self.result, path=__import__("pathlib").Path(chosen)), "Export failed")
        if ok:
            show_info(self, f"Saved {len(self.result.rows)} row(s) to:\n{path}", "Export complete")
