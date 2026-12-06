"""Add / edit forms. They check the obvious things first (friendly messages);
PostgreSQL constraints and triggers remain the final authority."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                             QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QVBoxLayout,
                             QWidget)

from database.exceptions import AppError
from repositories.production_repository import PRODUCTION_SYSTEMS, WATER_MANAGEMENT


class BaseForm(QDialog):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(440)
        self.layout_ = QVBoxLayout(self)
        self.form = QFormLayout()
        self.layout_.addLayout(self.form)
        self.hint = QLabel("")
        self.hint.setObjectName("pageSub")
        self.hint.setWordWrap(True)
        self.layout_.addWidget(self.hint)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("primary")
        buttons.accepted.connect(self._try_accept)
        buttons.rejected.connect(self.reject)
        self.layout_.addWidget(buttons)

    def validate(self):  # return an error string or None
        return None

    def _try_accept(self):
        error = self.validate()
        if error:
            QMessageBox.warning(self, "Check the form", error)
            return
        self.accept()


def _combo(items, current_id=None):
    box = QComboBox()
    for label, value in items:
        box.addItem(label, value)
    if current_id is not None:
        i = box.findData(current_id)
        if i >= 0:
            box.setCurrentIndex(i)
    return box


class FarmerForm(BaseForm):
    def __init__(self, parent, farmer=None):
        super().__init__(parent, "Edit farmer" if farmer else "Add farmer")
        self.name_edit = QLineEdit(farmer["farmer_name"] if farmer else "")
        self.name_edit.setMaxLength(120)
        self.form.addRow("Full name *", self.name_edit)
        self.hint.setText("The database stores a farmer's name only. Use the full name so two farmers are easy to tell apart.")

    def validate(self):
        return None if self.name_edit.text().strip() else "Please enter the farmer's name."

    def name(self):
        return self.name_edit.text().strip()


class NameForm(BaseForm):
    """One required name (used for a crop or a variety)."""
    def __init__(self, parent, title, label, current="", hint=""):
        super().__init__(parent, title)
        self.label = label
        self.name_edit = QLineEdit(current)
        self.name_edit.setMaxLength(120)
        self.form.addRow(f"{label} *", self.name_edit)
        self.hint.setText(hint)

    def validate(self):
        return None if self.name_edit.text().strip() else f"Please enter the {self.label.lower()}."

    def name(self):
        return self.name_edit.text().strip()


class FarmForm(BaseForm):
    def __init__(self, parent, farmers, farm=None):
        super().__init__(parent, "Edit farm" if farm else "Add farm")
        self.farmer_box = _combo([(f["farmer_name"], f["farmer_id"]) for f in farmers],
                                 farm["farmer_id"] if farm else None)
        self.name_edit = QLineEdit(farm["farm_name"] if farm else "")
        self.name_edit.setMaxLength(120)
        self.form.addRow("Responsible farmer *", self.farmer_box)
        self.form.addRow("Farm name *", self.name_edit)
        self.hint.setText("Each farm has exactly one primary responsible farmer.")

    def validate(self):
        if self.farmer_box.currentData() is None:
            return "Please register a farmer first, then select them here."
        return None if self.name_edit.text().strip() else "Please enter the farm name."

    def values(self):
        return self.farmer_box.currentData(), self.name_edit.text().strip()


class PlotForm(BaseForm):
    def __init__(self, parent, farms, districts, soils, plot=None):
        super().__init__(parent, "Edit plot" if plot else "Add plot")
        self.farm_box = _combo([(f"{f['farm_name']}  -  {f['farmer_name']}", f["farm_id"]) for f in farms],
                               plot["farm_id"] if plot else None)
        self.district_box = _combo([(d["district_name"], d["district_id"]) for d in districts],
                                   plot["district_id"] if plot else None)
        self.name_edit = QLineEdit(plot["plot_name"] if plot else "")
        self.name_edit.setMaxLength(120)
        self.locality_edit = QLineEdit((plot["locality"] or "") if plot else "")
        self.locality_edit.setMaxLength(150)
        self.area = QDoubleSpinBox()
        self.area.setDecimals(3)
        self.area.setRange(0, 1_000_000)
        self.area.setSingleStep(0.1)
        self.area.setSuffix(" ha")
        self.area.setSpecialValueText("Unknown")      # 0 means 'not recorded' -> stored as NULL, never 0
        if plot and plot["plot_area_ha"] is not None:
            self.area.setValue(float(plot["plot_area_ha"]))
        self.soil = QComboBox()
        self.soil.setEditable(True)
        self.soil.addItem("")
        self.soil.addItems(soils)
        if plot and plot["primary_soil_type"]:
            self.soil.setCurrentText(plot["primary_soil_type"])
        else:
            self.soil.setCurrentIndex(0)
        self.form.addRow("Farm *", self.farm_box)
        self.form.addRow("District *", self.district_box)
        self.form.addRow("Plot name *", self.name_edit)
        self.form.addRow("Locality", self.locality_edit)
        self.form.addRow("Plot area", self.area)
        self.form.addRow("Soil type", self.soil)
        self.hint.setText("Leave area as \"Unknown\" and soil blank if not recorded. Unknown is stored as empty, not zero.")

    def validate(self):
        if self.farm_box.currentData() is None:
            return "Please register a farm first, then select it here."
        if self.district_box.currentData() is None:
            return "No districts are available. Districts must exist before plots can be added."
        return None if self.name_edit.text().strip() else "Please enter the plot name."

    def values(self):
        area = None if self.area.value() <= 0 else Decimal(f"{self.area.value():.3f}")
        return (self.farm_box.currentData(), self.district_box.currentData(), self.name_edit.text().strip(),
                self.locality_edit.text().strip(), area, self.soil.currentText().strip())


# ----------------------------------------------------------------------------------------------------------
# Production cycles, plantings and harvests
# ----------------------------------------------------------------------------------------------------------
def _date_edit(value: date | None = None) -> QDateEdit:
    box = QDateEdit()
    box.setCalendarPopup(True)
    box.setDisplayFormat("dd MMM yyyy")
    d = value or date.today()
    box.setDate(QDate(d.year, d.month, d.day))
    return box


def _py_date(box: QDateEdit) -> date:
    d = box.date()
    return date(d.year(), d.month(), d.day())


def _dec(value: float, places: int = 3) -> Decimal:
    return Decimal(f"{value:.{places}f}")


class SeasonForm(BaseForm):
    def __init__(self, parent):
        super().__init__(parent, "Add season")
        self.name_edit = QLineEdit()
        self.name_edit.setMaxLength(60)
        self.name_edit.setPlaceholderText("e.g. Rainy season")
        self.year = QSpinBox()
        self.year.setRange(1990, 2100)
        self.year.setValue(date.today().year)
        self.form.addRow("Season name *", self.name_edit)
        self.form.addRow("Year *", self.year)
        self.hint.setText("A season is unique by name and year (for example Rainy season 2026).")

    def validate(self):
        return None if self.name_edit.text().strip() else "Please enter the season name."

    def values(self):
        return self.name_edit.text().strip(), self.year.value()


class CycleForm(BaseForm):
    def __init__(self, parent, repo, plots, seasons, cycle=None):
        super().__init__(parent, "Edit production cycle" if cycle else "Add production cycle")
        self.repo = repo
        self.plot_box = _combo(
            [(f"{p['farm_name']}  -  {p['plot_name']}  ({p['district_name']}, "
              f"{'area unknown' if p['plot_area_ha'] is None else str(p['plot_area_ha']) + ' ha'})", p["plot_id"])
             for p in plots], cycle["plot_id"] if cycle else None)
        self.season_box = QComboBox()
        self._load_seasons(seasons, cycle["season_id"] if cycle else None)
        add_season = QPushButton("New season...")
        add_season.clicked.connect(self._new_season)
        season_row = QHBoxLayout()
        season_row.addWidget(self.season_box, 1)
        season_row.addWidget(add_season)
        season_wrap = QWidget()
        season_wrap.setLayout(season_row)
        season_row.setContentsMargins(0, 0, 0, 0)

        self.start = _date_edit(cycle["cycle_start_date"] if cycle else None)
        self.open_cycle = QCheckBox("Cycle is still open (no end date yet)")
        self.end = _date_edit(cycle["cycle_end_date"] if cycle and cycle["cycle_end_date"] else None)
        has_end = bool(cycle and cycle["cycle_end_date"])
        self.open_cycle.setChecked(not has_end)
        self.end.setEnabled(has_end)
        self.open_cycle.toggled.connect(lambda c: self.end.setEnabled(not c))
        self.rain = QDoubleSpinBox()
        self.rain.setDecimals(1)
        self.rain.setRange(-1, 10000)
        self.rain.setSuffix(" mm")
        self.rain.setSpecialValueText("Not recorded")         # -1 means 'not recorded' -> NULL (0 mm is a real value)
        self.rain.setValue(float(cycle["rainfall_mm"]) if cycle and cycle["rainfall_mm"] is not None else -1)

        self.form.addRow("Plot *", self.plot_box)
        self.form.addRow("Season *", season_wrap)
        self.form.addRow("Start date *", self.start)
        self.form.addRow("End date", self.end)
        self.form.addRow("", self.open_cycle)
        self.form.addRow("Rainfall", self.rain)
        self.hint.setText("A plot can have several cycles in the same season or year. The database refuses to "
                          "shorten a cycle so that it excludes an existing planting or harvest.")

    def _load_seasons(self, seasons, current_id=None):
        self.season_box.clear()
        for s in seasons:
            self.season_box.addItem(f"{s['season_name']} {s['season_year']}", s["season_id"])
        if current_id is not None:
            i = self.season_box.findData(current_id)
            if i >= 0:
                self.season_box.setCurrentIndex(i)

    def _new_season(self):
        form = SeasonForm(self)
        if form.exec() != QDialog.DialogCode.Accepted:
            return
        name, year = form.values()
        try:
            new_id = self.repo.create_season(name, year)
        except AppError as exc:
            QMessageBox.warning(self, "Season not saved", exc.user_message)
            return
        self._load_seasons(self.repo.season_options(), new_id)

    def validate(self):
        if self.plot_box.currentData() is None:
            return "Please add a plot first, then select it here."
        if self.season_box.currentData() is None:
            return "Please add a season first (New season...)."
        if not self.open_cycle.isChecked() and _py_date(self.end) < _py_date(self.start):
            return "The end date cannot be before the start date."
        if -1 < self.rain.value() < 0:
            return "Rainfall cannot be negative."
        return None

    def values(self):
        end = None if self.open_cycle.isChecked() else _py_date(self.end)
        rain = None if self.rain.value() < 0 else _dec(self.rain.value(), 2)
        return (self.plot_box.currentData(), self.season_box.currentData(), _py_date(self.start), end, rain)


class PlantingForm(BaseForm):
    def __init__(self, parent, repo, cycle, planting=None):
        super().__init__(parent, "Edit crop planting" if planting else "Add crop planting")
        self.repo = repo
        self.cycle = cycle
        crops = repo.crop_options()
        self.crop_box = _combo([(c["crop_name"], c["crop_id"]) for c in crops])
        self.variety_box = QComboBox()
        current_crop = None
        if planting:
            row = repo.crop_of_variety(planting["variety_id"])
            current_crop = row["crop_id"] if row else None
            i = self.crop_box.findData(current_crop)
            if i >= 0:
                self.crop_box.setCurrentIndex(i)
        self.crop_box.currentIndexChanged.connect(lambda _i: self._load_varieties())
        self._load_varieties(planting["variety_id"] if planting else None)

        start = cycle["cycle_start_date"]
        self.date = _date_edit(planting["planting_date"] if planting else max(start, min(date.today(), cycle["cycle_end_date"] or date.today())))
        self.area = QDoubleSpinBox()
        self.area.setDecimals(3)
        self.area.setRange(0, 1_000_000)
        self.area.setSingleStep(0.1)
        self.area.setSuffix(" ha")
        if planting:
            self.area.setValue(float(planting["planted_area_ha"]))
        self.expected = QDoubleSpinBox()
        self.expected.setDecimals(4)
        self.expected.setRange(0, 1000)
        self.expected.setSuffix(" t/ha")
        self.expected.setSpecialValueText("Not recorded")
        if planting and planting["expected_yield_t_ha"] is not None:
            self.expected.setValue(float(planting["expected_yield_t_ha"]))
        self.water = _combo([(w, w) for w in WATER_MANAGEMENT], planting["water_management"] if planting else None)
        self.system = _combo([(s, s) for s in PRODUCTION_SYSTEMS], planting["production_system"] if planting else None)
        self.fert = QLineEdit(planting["fertilizer_notes"] or "" if planting else "")
        self.pest = QLineEdit(planting["pest_notes"] or "" if planting else "")
        self.notes = QLineEdit(planting["planting_notes"] or "" if planting else "")
        for w in (self.fert, self.pest, self.notes):
            w.setMaxLength(500)

        self.form.addRow("Crop *", self.crop_box)
        self.form.addRow("Variety *", self.variety_box)
        self.form.addRow("Planting date *", self.date)
        self.form.addRow("Planted area *", self.area)
        self.form.addRow("Expected yield", self.expected)
        self.form.addRow("Water management *", self.water)
        self.form.addRow("Production system *", self.system)
        self.form.addRow("Fertilizer / manure", self.fert)
        self.form.addRow("Pest / disease", self.pest)
        self.form.addRow("Planting notes", self.notes)
        end = cycle["cycle_end_date"]
        plot_area = cycle["plot_area_ha"]
        self.hint.setText(
            f"Cycle runs from {start:%d %b %Y} " + (f"to {end:%d %b %Y}. " if end else "(still open). ")
            + ("Plot area is unknown. " if plot_area is None else f"Plot area is {plot_area} ha. ")
            + "Planted areas of different crops may overlap (intercropping). Planted area is not harvested area.")

    def _load_varieties(self, current_id=None):
        self.variety_box.clear()
        crop_id = self.crop_box.currentData()
        if crop_id is None:
            return
        for v in self.repo.variety_options(crop_id):
            self.variety_box.addItem(v["variety_name"], v["variety_id"])
        if current_id is not None:
            i = self.variety_box.findData(current_id)
            if i >= 0:
                self.variety_box.setCurrentIndex(i)

    def validate(self):
        if self.variety_box.currentData() is None:
            return "Please choose a crop and one of its varieties."
        d = _py_date(self.date)
        if d < self.cycle["cycle_start_date"]:
            return "The planting date cannot be before the cycle start date."
        if self.cycle["cycle_end_date"] and d > self.cycle["cycle_end_date"]:
            return "The planting date cannot be after the cycle end date."
        if self.area.value() <= 0:
            return "Planted area must be greater than zero."
        plot_area = self.cycle["plot_area_ha"]
        if plot_area is not None and Decimal(f"{self.area.value():.3f}") > plot_area:
            return f"Planted area cannot exceed the known plot area ({plot_area} ha)."
        return None

    def values(self):
        expected = None if self.expected.value() <= 0 else _dec(self.expected.value(), 4)
        return (self.variety_box.currentData(), _py_date(self.date), _dec(self.area.value()), expected,
                self.water.currentData(), self.system.currentData(),
                self.fert.text(), self.pest.text(), self.notes.text())


class HarvestForm(BaseForm):
    """Record a harvest for one planting. Calls sp_record_harvest through the page."""

    def __init__(self, parent, row):
        super().__init__(parent, "Record harvest")
        self.row = row
        planted = row["planted_area_ha"]
        summary = QLabel(f"<b>{row['crop_name']}</b> ({row['variety_name']})<br>"
                         f"{row['farmer_name']}  -  {row['farm_name']}  -  {row['plot_name']}, {row['district_name']}<br>"
                         f"Planted {row['planting_date']:%d %b %Y}  -  planted area {planted} ha")
        summary.setWordWrap(True)
        self.layout_.insertWidget(0, summary)
        low = row["planting_date"]
        high = row["cycle_end_date"] or date.max
        default = max(low, min(date.today(), high))
        self.date = _date_edit(default)
        self.area = QDoubleSpinBox()
        self.area.setDecimals(3)
        self.area.setRange(0, 1_000_000)
        self.area.setSuffix(" ha")
        self.area.setValue(float(planted))
        self.kg = QDoubleSpinBox()
        self.kg.setDecimals(2)
        self.kg.setRange(0, 100_000_000)
        self.kg.setSingleStep(10)
        self.kg.setSuffix(" kg")
        self.kg.setGroupSeparatorShown(True)
        self.preview = QLabel("")
        self.preview.setObjectName("sectionTitle")
        self.notes = QLineEdit()
        self.notes.setMaxLength(500)
        self.form.addRow("Harvest date *", self.date)
        self.form.addRow("Actual harvested area *", self.area)
        self.form.addRow("Harvested production *", self.kg)
        self.form.addRow("Actual yield (preview)", self.preview)
        self.form.addRow("Production notes", self.notes)
        self.area.valueChanged.connect(self._update_preview)
        self.kg.valueChanged.connect(self._update_preview)
        self._update_preview()
        self.hint.setText("Yield uses the ACTUAL harvested area, not the planted area. Zero kilograms is allowed and "
                          "means a completed harvest with no production - different from \"not harvested\". "
                          "PostgreSQL checks the dates and areas again when you save.")

    def _update_preview(self):
        a, kg = self.area.value(), self.kg.value()
        self.preview.setText("-" if a <= 0 else f"{(kg / 1000) / a:.4f} t/ha")

    def validate(self):
        r = self.row
        d = _py_date(self.date)
        if d < r["planting_date"]:
            return "The harvest date cannot be before the planting date."
        if r["cycle_end_date"] and d > r["cycle_end_date"]:
            return "The harvest date cannot be after the production-cycle end date."
        if self.area.value() <= 0:
            return "Actual harvested area must be greater than zero."
        if Decimal(f"{self.area.value():.3f}") > r["planted_area_ha"]:
            return f"Actual harvested area cannot exceed the planted area ({r['planted_area_ha']} ha)."
        return None

    def values(self):
        return _py_date(self.date), _dec(self.area.value()), _dec(self.kg.value(), 2), self.notes.text()
