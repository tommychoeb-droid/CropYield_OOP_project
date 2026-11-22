"""
CropYield - Crop Yield Monitoring System
PROG211 Object-Oriented Programming 1 - Group Project (Agriculture domain)

A single-file Python OOP application with a PyQt6 GUI and a PostgreSQL database.
It records crop plots (farmer, crop, area, rainfall, inputs, pests) and, once the
crop is harvested, calculates and assesses the yield in tonnes per hectare.

Install (once):     py -m pip install PyQt6 psycopg2-binary
Run the GUI:        py CropYield.py
Console demo:       py CropYield.py --demo      (objects, inheritance, polymorphism)
Print SQL schema:   py CropYield.py --schema

Database settings are read from the environment (PGHOST, PGPORT, PGDATABASE,
PGUSER, PGPASSWORD) or typed into the "Database settings" window. Nothing is
hard-coded, and the database is created automatically if it does not exist.

Where each task of the brief lives in this file
    Task 1  GUI (PyQt6) ............ sections 6-7  (RecordDialog, CropYieldApp)
    Task 2  Classes & objects ...... section 2    (+ run_demo for object interaction)
    Task 3  Data structures ........ section 4    (RecordManager: dict + list + tuples)
    Task 4  Encapsulation .......... section 2    (private attributes, @property, getters/setters)
    Task 5  Inheritance ............ section 2    (single, hierarchical, multiple, super())
    Task 6  Polymorphism/interfaces  sections 2-3 (summary() overrides, abstract YieldAssessment)
    Task 7  PostgreSQL ............. section 5    (CropRepository, SCHEMA_SQL)

Licence: MIT - free to use, study, change and share (see README.md).
"""
from __future__ import annotations

import csv
import json
import os
import sys
from abc import ABC, abstractmethod
from datetime import date

try:
    import psycopg2
    from psycopg2 import sql
    from psycopg2.extras import RealDictCursor
except ImportError:          # the GUI still opens and explains how to fix this
    psycopg2 = None
    sql = None
    RealDictCursor = None

INSTALL_HINT = "The 'psycopg2' package is missing.\nInstall it with:  py -m pip install psycopg2-binary"

try:
    from PyQt6.QtCore import Qt, QDate
    from PyQt6.QtGui import QFont, QColor
    from PyQt6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
        QGridLayout, QTabWidget, QLabel, QPushButton, QLineEdit, QComboBox,
        QDoubleSpinBox, QDateEdit, QTextEdit, QTableWidget, QTableWidgetItem,
        QMessageBox, QDialog, QDialogButtonBox, QGroupBox, QHeaderView, QFileDialog,
        QFrame, QAbstractItemView, QCheckBox)
except ImportError:
    sys.exit("The 'PyQt6' package is missing.\nInstall it with:  py -m pip install PyQt6")


# =============================================================================
# 1. REFERENCE DATA  (tuples = immutable values, Task 3 extra credit)
# =============================================================================
DISTRICTS = ('Bo', 'Bombali', 'Bonthe', 'Falaba', 'Kailahun', 'Kambia', 'Karene',
             'Kenema', 'Koinadugu', 'Kono', 'Moyamba', 'Port Loko', 'Pujehun',
             'Tonkolili', 'Western Area Rural', 'Western Area Urban')
CROPS = ('Rice', 'Cassava', 'Maize', 'Groundnut', 'Sweet potato', 'Cocoa', 'Coffee',
         'Oil palm', 'Millet', 'Sorghum', 'Yam', 'Pepper', 'Vegetables', 'Other')
SOILS = ('Loam', 'Clay', 'Sandy', 'Silty', 'Laterite', 'Mixed / unknown')
WATER_METHODS = ('Rainfed', 'Irrigated', 'Supplementary irrigation')
SYSTEMS = ('Conventional', 'Organic')
_YEAR = date.today().year
SEASONS = (f'{_YEAR - 1}/{_YEAR} Dry season', f'{_YEAR} Rainy season',
           f'{_YEAR}/{_YEAR + 1} Dry season', f'{_YEAR + 1} Rainy season')

# Database columns, in the same order as CropRecord.db_values()
COLUMNS = ('farmer_name', 'farm_name', 'district', 'crop_name', 'variety', 'season',
           'planting_date', 'harvest_date', 'harvested_area_ha', 'harvested_kg',
           'target_t_ha', 'rainfall_mm', 'soil_type', 'fertilizer',
           'water_management', 'pest_notes', 'production_system', 'notes')


# =============================================================================
# 2. DOMAIN CLASSES  (Tasks 2, 4, 5, 6)
# =============================================================================
class CropRecord:
    """One crop plot followed from planting to harvest.

    Encapsulation (Task 4): the important fields are private (double underscore,
    so Python name-mangles them) and are only reachable through @property
    getters/setters that validate every value. Notes use plain getter/setter
    methods to show the classic style as well.
    """

    total_created = 0                 # CLASS attribute: shared by every record
    WATER_METHOD = 'Rainfed'          # overridden by the subclasses below

    def __init__(self, farmer, farm, district, crop, variety, season, planted, area_ha, *,
                 harvested_on=None, production_kg=None, target_t_ha=None,
                 rainfall_mm=None, soil='Mixed / unknown', fertilizer='',
                 pest_notes='', system='Conventional', notes='', record_id=None):
        self.__planted = None         # set first: harvest date is checked against it
        self.__harvested_on = None
        self.id = record_id           # public: assigned by the database
        self.farmer = farmer
        self.farm = farm
        self.district = district
        self.crop = crop
        self.variety = variety
        self.season = season
        self.planted = planted
        self.harvested_on = harvested_on
        self.area_ha = area_ha
        self.production_kg = production_kg
        self.target_t_ha = target_t_ha
        self.rainfall_mm = rainfall_mm
        self.soil = soil
        self.fertilizer = fertilizer
        self.pest_notes = pest_notes
        self.system = system
        self.set_notes(notes)
        CropRecord.total_created += 1

    # ---- static helpers (no self / cls needed) ----------------------------------
    @staticmethod
    def clean_text(value, label):
        text = str(value or '').strip()
        if not text:
            raise ValueError(f'{label} is required.')
        return text

    @staticmethod
    def to_number(value, label, *, positive=False, optional=False):
        if value is None or value == '':
            if optional:
                return None
            raise ValueError(f'{label} is required.')
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValueError(f'{label} must be a number.') from None
        if number < 0 or (positive and number == 0):
            raise ValueError(f'{label} must be ' + ('greater than zero.' if positive else 'zero or more.'))
        return number

    # ---- private fields exposed through validated properties ---------------------
    @property
    def farmer(self): return self.__farmer
    @farmer.setter
    def farmer(self, value): self.__farmer = self.clean_text(value, 'Farmer name')

    @property
    def farm(self): return self.__farm
    @farm.setter
    def farm(self, value): self.__farm = self.clean_text(value, 'Farm / plot name')

    @property
    def crop(self): return self.__crop
    @crop.setter
    def crop(self, value): self.__crop = self.clean_text(value, 'Crop')

    @property
    def variety(self): return self.__variety
    @variety.setter
    def variety(self, value): self.__variety = self.clean_text(value, 'Variety')

    @property
    def season(self): return self.__season
    @season.setter
    def season(self, value): self.__season = self.clean_text(value, 'Season')

    @property
    def area_ha(self): return self.__area_ha
    @area_ha.setter
    def area_ha(self, value): self.__area_ha = self.to_number(value, 'Harvested area', positive=True)

    @property
    def production_kg(self): return self.__production_kg
    @production_kg.setter
    def production_kg(self, value):          # None = not harvested yet; 0 = total crop failure
        self.__production_kg = self.to_number(value, 'Production', optional=True)

    @property
    def target_t_ha(self): return self.__target_t_ha
    @target_t_ha.setter
    def target_t_ha(self, value): self.__target_t_ha = self.to_number(value, 'Target yield', optional=True)

    @property
    def rainfall_mm(self): return self.__rainfall_mm
    @rainfall_mm.setter
    def rainfall_mm(self, value): self.__rainfall_mm = self.to_number(value, 'Rainfall', optional=True)

    @property
    def planted(self): return self.__planted
    @planted.setter
    def planted(self, value):
        if not isinstance(value, date):
            raise ValueError('Planting date is required.')
        if self.__harvested_on and self.__harvested_on < value:
            raise ValueError('Planting date cannot be after the harvest date.')
        self.__planted = value

    @property
    def harvested_on(self): return self.__harvested_on
    @harvested_on.setter
    def harvested_on(self, value):
        if value is not None and value < self.__planted:
            raise ValueError('Harvest date cannot be before the planting date.')
        self.__harvested_on = value

    # plain (non-@property) getter and setter, for comparison
    def get_notes(self): return self.__notes
    def set_notes(self, text): self.__notes = str(text or '').strip()
    notes = property(get_notes, set_notes)

    # ---- simple public attributes (no validation rules needed) ------------------
    @property
    def soil(self): return self.__soil
    @soil.setter
    def soil(self, value): self.__soil = str(value or 'Mixed / unknown').strip()

    @property
    def fertilizer(self): return self.__fertilizer
    @fertilizer.setter
    def fertilizer(self, value): self.__fertilizer = str(value or '').strip()

    @property
    def pest_notes(self): return self.__pest_notes
    @pest_notes.setter
    def pest_notes(self, value): self.__pest_notes = str(value or '').strip()

    @property
    def system(self): return self.__system
    @system.setter
    def system(self, value):
        if value not in SYSTEMS:
            raise ValueError(f'Production system must be one of: {", ".join(SYSTEMS)}.')
        self.__system = value

    @property
    def district(self): return self.__district
    @district.setter
    def district(self, value): self.__district = self.clean_text(value, 'District')

    @property
    def water(self):
        """Read-only: decided by the subclass, so it can never disagree with the class."""
        return self.WATER_METHOD

    # ---- calculated (read-only) properties --------------------------------------
    @property
    def is_harvested(self): return self.production_kg is not None

    @property
    def actual_t_ha(self):
        """Yield = tonnes harvested / hectares harvested."""
        if not self.is_harvested:
            return None
        return (self.production_kg / 1000) / self.area_ha

    @property
    def vs_target_pct(self):
        if self.actual_t_ha is None or not self.target_t_ha:
            return None
        return self.actual_t_ha / self.target_t_ha * 100

    @property
    def growing_days(self):
        end = self.harvested_on or date.today()
        return max(0, (end - self.planted).days)

    @property
    def rain_use_efficiency(self):
        """kg of crop per hectare for every mm of rain - a standard rainfed-farming indicator."""
        if not self.is_harvested or not self.rainfall_mm:
            return None
        return (self.production_kg / self.area_ha) / self.rainfall_mm

    # ---- behaviour --------------------------------------------------------------
    def summary(self):
        """Overridden in the subclasses (polymorphism)."""
        return f'{self.water} plot on {self.soil.lower()} soil.'

    def db_values(self):
        """Tuple in the same order as COLUMNS - used for INSERT / UPDATE."""
        return (self.farmer, self.farm, self.district, self.crop, self.variety, self.season,
                self.planted, self.harvested_on, self.area_ha, self.production_kg,
                self.target_t_ha, self.rainfall_mm, self.soil, self.fertilizer,
                self.water, self.pest_notes, self.system, self.notes)

    def export_dict(self):
        actual = self.actual_t_ha
        return {'id': self.id, 'farmer': self.farmer, 'farm': self.farm, 'district': self.district,
                'crop': self.crop, 'variety': self.variety, 'season': self.season,
                'water_management': self.water, 'production_system': self.system,
                'planting_date': self.planted.isoformat(),
                'harvest_date': self.harvested_on.isoformat() if self.harvested_on else '',
                'area_ha': self.area_ha, 'production_kg': self.production_kg,
                'actual_yield_t_ha': round(actual, 3) if actual is not None else None,
                'target_yield_t_ha': self.target_t_ha, 'rainfall_mm': self.rainfall_mm,
                'soil': self.soil, 'fertilizer': self.fertilizer,
                'pest_notes': self.pest_notes, 'notes': self.notes}

    @classmethod
    def create(cls, water, **fields):
        """Factory: choose the right subclass from the water-management type."""
        return RECORD_TYPES.get(water, RainfedRecord)(**fields)

    @classmethod
    def from_row(cls, row):
        """Build a record from a database row (dict)."""
        def num(value): return None if value is None else float(value)
        return cls.create(
            row['water_management'], farmer=row['farmer_name'], farm=row['farm_name'],
            district=row['district'], crop=row['crop_name'], variety=row['variety'],
            season=row['season'], planted=row['planting_date'],
            harvested_on=row['harvest_date'], area_ha=num(row['harvested_area_ha']),
            production_kg=num(row['harvested_kg']), target_t_ha=num(row['target_t_ha']),
            rainfall_mm=num(row['rainfall_mm']), soil=row['soil_type'],
            fertilizer=row['fertilizer'], pest_notes=row['pest_notes'],
            system=row['production_system'], notes=row['notes'], record_id=row['id'])

    def __str__(self):
        return f'#{self.id} {self.crop} ({self.variety}) - {self.farmer}, {self.farm}'

    def __repr__(self):
        return f'{type(self).__name__}(id={self.id}, crop={self.crop!r}, area_ha={self.area_ha})'


# ---- Inheritance (Task 5) ------------------------------------------------------
# Hierarchical: IrrigatedRecord and RainfedRecord both extend CropRecord.
# Single: each of them on its own is also single inheritance.
class IrrigatedRecord(CropRecord):
    WATER_METHOD = 'Irrigated'

    def summary(self):
        return f'{super().summary()} Irrigated: review water scheduling and drainage.'


class RainfedRecord(CropRecord):
    WATER_METHOD = 'Rainfed'

    def summary(self):
        return f'{super().summary()} Rainfed: monitor rainfall distribution and soil moisture.'


# Multiple inheritance: a plot that depends on rain but is topped up by irrigation.
# super() walks the MRO: Supplementary -> Irrigated -> Rainfed -> CropRecord.
class SupplementaryRecord(IrrigatedRecord, RainfedRecord):
    WATER_METHOD = 'Supplementary irrigation'

    def summary(self):
        return f'Rain plus irrigation top-up. {super().summary()}'


RECORD_TYPES = {cls.WATER_METHOD: cls for cls in (RainfedRecord, IrrigatedRecord, SupplementaryRecord)}


# =============================================================================
# 3. ABSTRACT BASE CLASS / INTERFACE  (Task 6)
# =============================================================================
class YieldAssessment(ABC):
    """Interface: every assessment must implement assess(record)."""

    @abstractmethod
    def assess(self, record: CropRecord) -> str:
        ...

    @staticmethod
    def for_record(record: CropRecord) -> 'YieldAssessment':
        return OrganicAssessment() if record.system == 'Organic' else StandardAssessment()


class StandardAssessment(YieldAssessment):
    """Compares actual yield with the farmer's target (guide thresholds: 100% and 80%)."""

    def assess(self, record):
        if not record.is_harvested:
            return f'Not harvested yet ({record.growing_days} days since planting).'
        text = f'Actual yield {record.actual_t_ha:.2f} t/ha'
        pct = record.vs_target_pct
        if pct is None:
            return text + ' (no target set).'
        if pct >= 100:
            verdict = 'at or above target'
        elif pct >= 80:
            verdict = 'slightly below target'
        else:
            verdict = 'well below target: review inputs, pests, rainfall and planting date'
        return f'{text} = {pct:.0f}% of target ({verdict}).'


class OrganicAssessment(StandardAssessment):
    def assess(self, record):
        return (super().assess(record) +
                ' Organic system: also review soil health, compost/manure inputs and pest observations.')


# =============================================================================
# 4. IN-MEMORY DATA STRUCTURES  (Task 3)
# =============================================================================
class RecordManager:
    """Keeps all loaded records in memory.

    dict  {id: record}   -> fast lookup, add, update and delete by id
    list  (built on demand) -> ordered display and searching
    tuple                -> immutable (key, value) pairs and constants
    """

    def __init__(self):
        self._records = {}

    def __len__(self):
        return len(self._records)

    def load(self, records):
        self._records = {r.id: r for r in records}

    def add(self, record):
        if record.id is None or record.id in self._records:
            raise ValueError('Record needs a new, unique id before it is added.')
        self._records[record.id] = record

    def update(self, record):
        if record.id not in self._records:
            raise KeyError(f'Record {record.id} does not exist.')
        self._records[record.id] = record

    def delete(self, record_id):
        return self._records.pop(record_id, None)

    def get(self, record_id):
        return self._records.get(record_id)

    def all(self):
        return sorted(self._records.values(), key=lambda r: r.id, reverse=True)

    def search(self, term=''):
        term = term.strip().lower()
        if not term:
            return self.all()
        return [r for r in self.all()
                if term in ' '.join((r.farmer, r.farm, r.district, r.crop, r.variety, r.season)).lower()]

    def by_crop(self):
        groups = {}
        for record in self.all():
            groups.setdefault(record.crop, []).append(record)
        return groups

    def totals(self):
        """Area-weighted yield over harvested plots only (never averages different areas blindly)."""
        harvested = [r for r in self._records.values() if r.is_harvested]
        tonnes = sum(r.production_kg for r in harvested) / 1000
        area = sum(r.area_ha for r in harvested)
        return {'records': len(self._records), 'harvested': len(harvested), 'tonnes': tonnes,
                'avg_yield': tonnes / area if area else None}

    def display(self):
        lines = [f'{"ID":>3}  {"Farmer":<18}{"Crop":<10}{"Water":<26}{"Area ha":>8}{"t/ha":>9}']
        for r in self.all():
            actual = f'{r.actual_t_ha:.2f}' if r.actual_t_ha is not None else 'pending'
            lines.append(f'{r.id:>3}  {r.farmer:<18}{r.crop:<10}{r.water:<26}{r.area_ha:>8.2f}{actual:>9}')
        return '\n'.join(lines)


# =============================================================================
# 5. DATABASE  (Task 7)
# =============================================================================
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS crop_records (
    id                 SERIAL PRIMARY KEY,
    farmer_name        VARCHAR(120)  NOT NULL,
    farm_name          VARCHAR(120)  NOT NULL,
    district           VARCHAR(80)   NOT NULL,
    crop_name          VARCHAR(80)   NOT NULL,
    variety            VARCHAR(100)  NOT NULL,
    season             VARCHAR(60)   NOT NULL,
    planting_date      DATE          NOT NULL,
    harvest_date       DATE,
    harvested_area_ha  NUMERIC(12,3) NOT NULL CHECK (harvested_area_ha > 0),
    harvested_kg       NUMERIC(14,2) CHECK (harvested_kg IS NULL OR harvested_kg >= 0),
    target_t_ha        NUMERIC(10,3) CHECK (target_t_ha IS NULL OR target_t_ha >= 0),
    rainfall_mm        NUMERIC(10,2) CHECK (rainfall_mm IS NULL OR rainfall_mm >= 0),
    soil_type          VARCHAR(60),
    fertilizer         TEXT,
    water_management   VARCHAR(60)   NOT NULL,
    pest_notes         TEXT,
    production_system  VARCHAR(40)   NOT NULL,
    notes              TEXT,
    created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CHECK (harvest_date IS NULL OR harvest_date >= planting_date)
);
CREATE INDEX IF NOT EXISTS idx_crop_records_crop   ON crop_records (crop_name);
CREATE INDEX IF NOT EXISTS idx_crop_records_season ON crop_records (season);
"""


def default_db_settings():
    return {'host': os.getenv('PGHOST', 'localhost'), 'port': os.getenv('PGPORT', '5432'),
            'dbname': os.getenv('PGDATABASE', 'crop_yield_db'), 'user': os.getenv('PGUSER', 'postgres'),
            'password': os.getenv('PGPASSWORD', '')}


class CropRepository:
    """All SQL lives here. Every query is parameterised (%s) to prevent SQL injection."""

    def __init__(self):
        self.conn = None

    def connect(self, settings):
        if psycopg2 is None:
            raise RuntimeError(INSTALL_HINT)
        self.close()
        params = {'host': settings['host'], 'port': settings['port'], 'dbname': settings['dbname'],
                  'user': settings['user'], 'password': settings['password'] or None,
                  'connect_timeout': 5}
        try:
            self.conn = psycopg2.connect(**params)
        except psycopg2.OperationalError as error:
            message = str(error)
            if 'database' not in message or 'does not exist' not in message:
                raise
            self._create_database(params)          # first run: create crop_yield_db for the user
            self.conn = psycopg2.connect(**params)
        with self.conn.cursor() as cur:
            cur.execute(SCHEMA_SQL)
        self.conn.commit()

    @staticmethod
    def _create_database(params):
        admin = psycopg2.connect(**{**params, 'dbname': 'postgres'})
        admin.autocommit = True
        with admin.cursor() as cur:
            cur.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(params['dbname'])))
        admin.close()

    def add(self, record):
        placeholders = ', '.join(['%s'] * len(COLUMNS))
        query = f'INSERT INTO crop_records ({", ".join(COLUMNS)}) VALUES ({placeholders}) RETURNING id'
        with self.conn.cursor() as cur:
            cur.execute(query, record.db_values())
            new_id = cur.fetchone()[0]
        self.conn.commit()
        return new_id

    def update(self, record):
        assignments = ', '.join(f'{col} = %s' for col in COLUMNS)
        with self.conn.cursor() as cur:
            cur.execute(f'UPDATE crop_records SET {assignments} WHERE id = %s',
                        record.db_values() + (record.id,))
            if cur.rowcount == 0:
                raise ValueError('Record not found - it may have been deleted.')
        self.conn.commit()

    def delete(self, record_id):
        with self.conn.cursor() as cur:
            cur.execute('DELETE FROM crop_records WHERE id = %s', (record_id,))
        self.conn.commit()

    def fetch_all(self):
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute('SELECT * FROM crop_records ORDER BY id DESC')
            rows = cur.fetchall()
        self.conn.commit()
        return [CropRecord.from_row(row) for row in rows]

    def crop_summary(self):
        """Productivity per crop. Yield is area-weighted and uses harvested plots only."""
        with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT crop_name,
                       COUNT(*)                                   AS plots,
                       COUNT(harvested_kg)                        AS harvested_plots,
                       SUM(harvested_area_ha)                     AS area_ha,
                       COALESCE(SUM(harvested_kg), 0) / 1000      AS tonnes,
                       (SUM(harvested_kg) / 1000) /
                         NULLIF(SUM(harvested_area_ha) FILTER (WHERE harvested_kg IS NOT NULL), 0) AS avg_yield
                FROM crop_records GROUP BY crop_name ORDER BY crop_name""")
            rows = [dict(row) for row in cur.fetchall()]
        self.conn.commit()
        return rows

    def rollback(self):
        if self.conn:
            self.conn.rollback()

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None


# =============================================================================
# 6. FORMS / DIALOGS  (Task 1)
# =============================================================================
def py_date(qdate):
    return date(qdate.year(), qdate.month(), qdate.day())


class RecordDialog(QDialog):
    """Add / edit form for one crop record."""

    def __init__(self, parent=None, record=None):
        super().__init__(parent)
        self.record = record
        self.result_record = None
        self.setWindowTitle('Edit crop record' if record else 'Add crop record')
        self.setMinimumWidth(540)
        self.form = QFormLayout(self)
        self.w = {}

        self.w['farmer'] = self.add_line('Farmer name *')
        self.w['farm'] = self.add_line('Farm / plot name *')
        self.w['district'] = self.add_combo('District *', DISTRICTS)
        self.w['crop'] = self.add_combo('Crop *', CROPS, editable=True)
        self.w['variety'] = self.add_line('Variety * (e.g. NERICA-L19, TME 419)')
        self.w['season'] = self.add_combo('Season *', SEASONS, editable=True)
        self.w['planted'] = self.add_date('Planting date *')
        self.w['area'] = self.add_number('Harvested area (hectares) *', 0.001, 100000, 3)
        self.w['target'] = self.add_number('Target yield (tonnes/hectare)', 0, 10000, 3)
        self.w['rain'] = self.add_number('Season rainfall (mm)', 0, 100000, 1)
        self.w['soil'] = self.add_combo('Soil type', SOILS, editable=True)
        self.w['fertilizer'] = self.add_line('Fertilizer / manure used')
        self.w['water'] = self.add_combo('Water management', WATER_METHODS)
        self.w['system'] = self.add_combo('Production system', SYSTEMS)
        self.w['pests'] = self.add_line('Pest / disease observations')

        self.harvest_check = QCheckBox('Harvest has been completed')
        self.form.addRow(self.harvest_check)
        self.w['harvestdate'] = self.add_date('Harvest date')
        self.w['production'] = self.add_number('Total harvested (kg) - enter 0 for crop failure', 0, 1e9, 2)
        self.harvest_check.toggled.connect(self.toggle_harvest)
        self.toggle_harvest(False)

        self.w['notes'] = QTextEdit()
        self.w['notes'].setMaximumHeight(60)
        self.form.addRow('Field notes', self.w['notes'])
        hint = QLabel('Yield (t/ha) = tonnes harvested / hectares harvested. '
                      'Leave harvest unticked while the crop is still growing.')
        hint.setWordWrap(True)
        self.form.addRow(hint)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.validate)
        buttons.rejected.connect(self.reject)
        self.form.addRow(buttons)
        if record:
            self.load_record(record)

    # ---- small widget factories ---------------------------------------------------
    def add_line(self, label):
        widget = QLineEdit()
        self.form.addRow(label, widget)
        return widget

    def add_combo(self, label, items, editable=False):
        widget = QComboBox()
        widget.addItems(items)
        widget.setEditable(editable)
        self.form.addRow(label, widget)
        return widget

    def add_number(self, label, minimum, maximum, decimals):
        widget = QDoubleSpinBox()
        widget.setRange(minimum, maximum)
        widget.setDecimals(decimals)
        widget.setGroupSeparatorShown(True)
        self.form.addRow(label, widget)
        return widget

    def add_date(self, label):
        widget = QDateEdit(QDate.currentDate())
        widget.setCalendarPopup(True)
        widget.setDisplayFormat('dd MMM yyyy')
        self.form.addRow(label, widget)
        return widget

    def toggle_harvest(self, checked):
        self.w['harvestdate'].setEnabled(checked)
        self.w['production'].setEnabled(checked)

    # ---- data in / out ------------------------------------------------------------
    def load_record(self, r):
        for key, value in (('farmer', r.farmer), ('farm', r.farm), ('variety', r.variety),
                           ('fertilizer', r.fertilizer), ('pests', r.pest_notes)):
            self.w[key].setText(value)
        for key, value in (('district', r.district), ('crop', r.crop), ('season', r.season),
                           ('soil', r.soil), ('water', r.water), ('system', r.system)):
            self.w[key].setCurrentText(value)
        self.w['planted'].setDate(QDate(r.planted.year, r.planted.month, r.planted.day))
        self.w['area'].setValue(r.area_ha)
        self.w['target'].setValue(r.target_t_ha or 0)
        self.w['rain'].setValue(r.rainfall_mm or 0)
        self.w['notes'].setPlainText(r.notes)
        if r.is_harvested:
            self.harvest_check.setChecked(True)
            self.w['production'].setValue(r.production_kg)
            if r.harvested_on:
                d = r.harvested_on
                self.w['harvestdate'].setDate(QDate(d.year, d.month, d.day))

    def build_record(self):
        w = self.w
        harvested = self.harvest_check.isChecked()
        return CropRecord.create(
            w['water'].currentText(),
            farmer=w['farmer'].text(), farm=w['farm'].text(), district=w['district'].currentText(),
            crop=w['crop'].currentText(), variety=w['variety'].text(), season=w['season'].currentText(),
            planted=py_date(w['planted'].date()), area_ha=w['area'].value(),
            harvested_on=py_date(w['harvestdate'].date()) if harvested else None,
            production_kg=w['production'].value() if harvested else None,
            target_t_ha=w['target'].value() or None, rainfall_mm=w['rain'].value() or None,
            soil=w['soil'].currentText(), fertilizer=w['fertilizer'].text(),
            pest_notes=w['pests'].text(), system=w['system'].currentText(),
            notes=w['notes'].toPlainText(), record_id=self.record.id if self.record else None)

    def validate(self):
        try:
            self.result_record = self.build_record()   # the class setters do the validation
        except ValueError as error:
            QMessageBox.warning(self, 'Please check the form', str(error))
            return
        self.accept()


class ConnectionDialog(QDialog):
    """Lets the user type PostgreSQL connection details (nothing is stored on disk)."""

    def __init__(self, parent, settings):
        super().__init__(parent)
        self.setWindowTitle('Database settings')
        self.setMinimumWidth(380)
        form = QFormLayout(self)
        self.fields = {}
        for key, label in (('host', 'Host'), ('port', 'Port'), ('dbname', 'Database'),
                           ('user', 'User'), ('password', 'Password')):
            edit = QLineEdit(str(settings.get(key, '')))
            if key == 'password':
                edit.setEchoMode(QLineEdit.EchoMode.Password)
            self.fields[key] = edit
            form.addRow(label, edit)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self):
        return {key: (edit.text() if key == 'password' else edit.text().strip())
                for key, edit in self.fields.items()}


# =============================================================================
# 7. MAIN WINDOW  (Task 1)
# =============================================================================
APP_STYLE = """
QMainWindow, QWidget { background:#f4f7f5; color:#20332b; font-size:13px; }
QPushButton { background:#1d7049; color:white; padding:8px 14px; border-radius:5px; }
QPushButton:hover { background:#25905d; }
QPushButton:disabled { background:#9db3a7; }
QLineEdit, QComboBox, QDoubleSpinBox, QDateEdit, QTextEdit {
    background:white; padding:6px; border:1px solid #cbd8d0; border-radius:4px; }
QTableWidget { background:white; alternate-background-color:#f1f6f3; }
QHeaderView::section { background:#e5eee8; padding:7px; border:0; }
QGroupBox { font-weight:bold; border:1px solid #cbd8d0; border-radius:6px; margin-top:10px; padding-top:8px; }
QGroupBox::title { subcontrol-origin: margin; left:10px; }
"""

ABOUT_HTML = """
<h3>About CropYield and Digital Public Goods (DPG) alignment</h3>
<p>CropYield helps extension officers, cooperatives and smallholder farmers keep
simple, comparable yield records so that decisions on seed, inputs and planting
dates are based on evidence.</p>
<ol>
<li><b>SDG relevance</b> - supports SDG 2 (Zero Hunger) through better agricultural productivity data.</li>
<li><b>Open licensing</b> - released under the MIT licence.</li>
<li><b>Clear ownership</b> - owned and maintained by the project group (see README).</li>
<li><b>Platform independence</b> - Python, PyQt6 and PostgreSQL are open source and run on Windows, Linux and macOS.</li>
<li><b>Documentation</b> - README, SQL schema, sample usage and a project report.</li>
<li><b>Data extraction</b> - one-click export to open formats (CSV and JSON); standard SQL database.</li>
<li><b>Privacy</b> - stores only farm and farmer names; database passwords are never saved to disk.</li>
<li><b>Standards and best practice</b> - parameterised SQL, input validation, documented code, OOP design.</li>
<li><b>Do no harm</b> - data validation, no sensitive personal data, advice is a guide, not a command.</li>
</ol>
<p><i>Recorded associations (e.g. rainfall and yield) do not prove cause and effect.
Compare like with like: same crop, similar season and area definition.</i></p>
"""


def set_cell(table, row, col, text, right=False, background=None):
    item = QTableWidgetItem(str(text))
    if right:
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    if background:
        item.setBackground(QColor(background))
    table.setItem(row, col, item)


def make_table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(True)
    table.verticalHeader().setVisible(False)
    return table


class CropYieldApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.repo = CropRepository()
        self.manager = RecordManager()
        self.db_settings = default_db_settings()
        self.visible = []                    # records currently shown in the table
        self.setWindowTitle('CropYield | Crop Yield Monitoring System')
        self.resize(1280, 780)
        self.setStyleSheet(APP_STYLE)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.addWidget(self.build_header())
        self.tabs = QTabWidget()
        self.tabs.addTab(self.build_dashboard(), 'Dashboard')
        self.tabs.addTab(self.build_records_tab(), 'Crop records')
        self.tabs.addTab(self.build_about_tab(), 'About && DPG')
        layout.addWidget(self.tabs)
        self.setCentralWidget(root)
        self.statusBar().showMessage('Ready')
        self.connect_db()

    # ---- building the screens -----------------------------------------------------
    def build_header(self):
        header = QFrame()
        header.setStyleSheet('QFrame{background:#174b35;border-radius:8px} QLabel{background:transparent;color:white}')
        row = QHBoxLayout(header)
        title = QLabel('CropYield\nAGRICULTURAL FIELD DATA  •  HARVEST  •  PRODUCTIVITY')
        title.setStyleSheet('font-size:20px;font-weight:bold')
        row.addWidget(title)
        row.addStretch()
        self.status = QLabel('Connecting to PostgreSQL...')
        row.addWidget(self.status)
        settings_button = QPushButton('Database settings')
        settings_button.clicked.connect(self.open_settings)
        row.addWidget(settings_button)
        return header

    def build_dashboard(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel('Monitor farm records and compare crop productivity across seasons.'))
        grid = QGridLayout()
        self.metrics = {}
        for col, (key, label) in enumerate((('records', 'Crop records'), ('harvested', 'Harvests recorded'),
                                            ('tonnes', 'Total production (tonnes)'),
                                            ('avg_yield', 'Average yield (t/ha)'))):
            box = QGroupBox(label)
            inner = QVBoxLayout(box)
            value = QLabel('—')
            value.setStyleSheet('font-size:26px;font-weight:bold;color:#174b35')
            inner.addWidget(value)
            self.metrics[key] = value
            grid.addWidget(box, 0, col)
        layout.addLayout(grid)

        crop_box = QGroupBox('Productivity by crop (harvested plots, weighted by area)')
        crop_layout = QVBoxLayout(crop_box)
        self.crop_table = make_table(['Crop', 'Plots', 'Harvested', 'Area ha', 'Tonnes', 'Yield t/ha'])
        crop_layout.addWidget(self.crop_table)
        layout.addWidget(crop_box)

        note = QLabel('Yield = harvested production (tonnes) / harvested area (hectares). Compare like crops, '
                      'varieties and seasons - a good cassava yield is not comparable with a good rice yield.')
        note.setWordWrap(True)
        note.setStyleSheet('background:#e3efe7;padding:10px;border-radius:5px')
        layout.addWidget(note)
        return page

    def build_records_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText('Search farmer, farm, crop, variety, district or season')
        self.search.textChanged.connect(self.refresh_table)
        bar.addWidget(self.search)
        for text, handler in (('Add record', self.add_record), ('Edit selected', self.edit_record),
                              ('Delete', self.delete_record), ('Reload', self.reload_from_db),
                              ('Export CSV / JSON', self.export_records)):
            button = QPushButton(text)
            button.clicked.connect(handler)
            bar.addWidget(button)
        layout.addLayout(bar)

        self.table = make_table(['ID', 'Farmer', 'Farm', 'District', 'Crop', 'Season', 'Water',
                                 'Area ha', 'Harvest kg', 'Actual t/ha', 'Target t/ha', 'vs target'])
        self.table.itemSelectionChanged.connect(self.show_assessment)
        self.table.doubleClicked.connect(lambda _index: self.edit_record())
        layout.addWidget(self.table)

        self.assessment = QLabel('Select a record to see its assessment.')
        self.assessment.setWordWrap(True)
        self.assessment.setStyleSheet('background:#e3efe7;padding:10px;border-radius:5px')
        layout.addWidget(self.assessment)
        return page

    def build_about_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        text = QLabel(ABOUT_HTML)
        text.setWordWrap(True)
        text.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(text)
        layout.addStretch()
        return page

    # ---- database connection --------------------------------------------------------
    def connect_db(self):
        try:
            self.repo.connect(self.db_settings)
        except Exception as error:
            self.status.setText('● Database not connected')
            QMessageBox.critical(
                self, 'Database connection failed',
                f'{error}\n\nCheck that PostgreSQL is running, then click "Database settings" '
                'to enter the correct host, user and password.')
            return False
        self.status.setText('● PostgreSQL connected')
        self.reload_from_db()
        return True

    def open_settings(self):
        dialog = ConnectionDialog(self, self.db_settings)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.db_settings = dialog.values()
            self.connect_db()

    def ensure_connected(self):
        if self.repo.conn is not None:
            return True
        QMessageBox.information(self, 'Not connected', 'Connect to PostgreSQL first (Database settings).')
        return False

    # ---- loading and showing data -----------------------------------------------------
    def reload_from_db(self):
        if not self.ensure_connected():
            return
        try:
            self.manager.load(self.repo.fetch_all())
            self.refresh_table()
            self.refresh_dashboard()
        except Exception as error:
            self.repo.rollback()
            QMessageBox.warning(self, 'Load error', str(error))

    def refresh_table(self):
        self.visible = self.manager.search(self.search.text())
        self.table.setRowCount(0)
        for r in self.visible:
            row = self.table.rowCount()
            self.table.insertRow(row)
            pct = r.vs_target_pct
            colour = None if pct is None else ('#d6efdc' if pct >= 100 else '#fff1c9' if pct >= 80 else '#f8d7d7')
            values = (r.id, r.farmer, r.farm, r.district, r.crop, r.season, r.water, f'{r.area_ha:,.3f}',
                      f'{r.production_kg:,.1f}' if r.is_harvested else 'Growing',
                      f'{r.actual_t_ha:.3f}' if r.is_harvested else '—',
                      f'{r.target_t_ha:.3f}' if r.target_t_ha is not None else '—',
                      f'{pct:.0f}%' if pct is not None else '—')
            for col, value in enumerate(values):
                set_cell(self.table, row, col, value, right=col in (0, 7, 8, 9, 10, 11),
                         background=colour if col == 11 else None)
        self.assessment.setText('Select a record to see its assessment.')

    def refresh_dashboard(self):
        totals = self.manager.totals()
        self.metrics['records'].setText(str(totals['records']))
        self.metrics['harvested'].setText(str(totals['harvested']))
        self.metrics['tonnes'].setText(f"{totals['tonnes']:,.2f}")
        self.metrics['avg_yield'].setText('—' if totals['avg_yield'] is None else f"{totals['avg_yield']:.2f}")
        self.crop_table.setRowCount(0)
        try:
            rows = self.repo.crop_summary()
        except Exception as error:
            self.repo.rollback()
            QMessageBox.warning(self, 'Dashboard error', str(error))
            return
        for row_data in rows:
            row = self.crop_table.rowCount()
            self.crop_table.insertRow(row)
            area = float(row_data['area_ha'] or 0)
            avg = row_data['avg_yield']
            for col, value in enumerate((row_data['crop_name'], row_data['plots'], row_data['harvested_plots'],
                                         f'{area:,.2f}', f"{float(row_data['tonnes']):,.2f}",
                                         '—' if avg is None else f'{float(avg):.2f}')):
                set_cell(self.crop_table, row, col, value, right=col > 0)

    def selected_record(self, warn=True):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.visible):
            if warn:
                QMessageBox.information(self, 'Select a record', 'Select a crop record in the table first.')
            return None
        return self.visible[row]

    def show_assessment(self):
        record = self.selected_record(warn=False)
        if record:
            advice = YieldAssessment.for_record(record).assess(record)
            extra = ''
            if record.rain_use_efficiency is not None:
                extra = f'\nRain-use efficiency: {record.rain_use_efficiency:.2f} kg/ha per mm of rain.'
            self.assessment.setText(f'{advice}\n{record.summary()}{extra}')

    # ---- CRUD handlers ------------------------------------------------------------
    def add_record(self):
        if not self.ensure_connected():
            return
        dialog = RecordDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        record = dialog.result_record
        try:
            record.id = self.repo.add(record)
            self.manager.add(record)
        except Exception as error:
            self.repo.rollback()
            QMessageBox.critical(self, 'Save failed', str(error))
            return
        self.statusBar().showMessage(f'Record #{record.id} saved.')
        self.refresh_table()
        self.refresh_dashboard()

    def edit_record(self):
        current = self.selected_record()
        if not current or not self.ensure_connected():
            return
        dialog = RecordDialog(self, current)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        record = dialog.result_record
        try:
            self.repo.update(record)
            self.manager.update(record)
        except Exception as error:
            self.repo.rollback()
            QMessageBox.critical(self, 'Update failed', str(error))
            return
        self.statusBar().showMessage(f'Record #{record.id} updated.')
        self.refresh_table()
        self.refresh_dashboard()

    def delete_record(self):
        current = self.selected_record()
        if not current or not self.ensure_connected():
            return
        answer = QMessageBox.question(self, 'Confirm delete',
                                      f'Delete the {current.crop} record for {current.farmer} ({current.farm})?')
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.repo.delete(current.id)
            self.manager.delete(current.id)
        except Exception as error:
            self.repo.rollback()
            QMessageBox.critical(self, 'Delete failed', str(error))
            return
        self.statusBar().showMessage(f'Record #{current.id} deleted.')
        self.refresh_table()
        self.refresh_dashboard()

    def export_records(self):
        if not self.visible:
            QMessageBox.information(self, 'No records', 'There are no records to export.')
            return
        path, _ = QFileDialog.getSaveFileName(self, 'Export records', 'crop_yield_records.csv',
                                              'CSV files (*.csv);;JSON files (*.json)')
        if not path:
            return
        rows = [r.export_dict() for r in self.visible]
        try:
            if path.lower().endswith('.json'):
                with open(path, 'w', encoding='utf-8') as handle:
                    json.dump(rows, handle, indent=2, ensure_ascii=False)
            else:
                with open(path, 'w', newline='', encoding='utf-8-sig') as handle:   # opens cleanly in Excel
                    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                    writer.writeheader()
                    writer.writerows(rows)
        except OSError as error:
            QMessageBox.critical(self, 'Export failed', str(error))
            return
        QMessageBox.information(self, 'Export complete', f'{len(rows)} record(s) exported to:\n{path}')

    def closeEvent(self, event):
        self.repo.close()
        event.accept()


# =============================================================================
# 8. CONSOLE DEMO  (Task 2: "demonstrate object creation and interaction")
# =============================================================================
def run_demo():
    print('=== 1. Creating objects (each subclass chosen by the factory) ===')
    manager = RecordManager()
    base = dict(district='Bo', season='2026 Rainy season', planted=date(2026, 5, 20))
    plots = [
        CropRecord.create('Rainfed', farmer='Aminata Kamara', farm='Njala Upland', crop='Rice',
                          variety='NERICA-L19', area_ha=2.0, production_kg=3600, target_t_ha=2.0,
                          rainfall_mm=1800, harvested_on=date(2026, 10, 2), record_id=1, **base),
        CropRecord.create('Irrigated', farmer='Mohamed Sesay', farm='Lowland Swamp', crop='Rice',
                          variety='ROK 3', area_ha=1.5, production_kg=4800, target_t_ha=3.0,
                          harvested_on=date(2026, 9, 28), system='Organic', record_id=2, **base),
        CropRecord.create('Supplementary irrigation', farmer='Fatmata Bangura', farm='Hill Garden',
                          crop='Maize', variety='Local', area_ha=0.8, record_id=3, **base),
    ]
    for plot in plots:
        manager.add(plot)
    print(manager.display())
    print(f'\nRecords created so far (class attribute): {CropRecord.total_created}')

    print('\n=== 2. Polymorphism: same call, different behaviour ===')
    for plot in plots:
        print(f'{type(plot).__name__:<20} -> {plot.summary()}')

    print('\n=== 3. Multiple inheritance: method resolution order ===')
    print(' -> '.join(cls.__name__ for cls in SupplementaryRecord.__mro__))

    print('\n=== 4. Abstract base class: assessments ===')
    for plot in plots:
        print(f'{plot.farmer:<16}{YieldAssessment.for_record(plot).assess(plot)}')
    try:
        YieldAssessment()
    except TypeError as error:
        print(f'Cannot instantiate the abstract class: {error}')

    print('\n=== 5. Encapsulation: validation through setters ===')
    try:
        plots[0].area_ha = -4
    except ValueError as error:
        print(f'Rejected: {error}')
    try:
        plots[0].harvested_on = date(2026, 1, 1)
    except ValueError as error:
        print(f'Rejected: {error}')
    print(f'plot.__area_ha does not exist: {hasattr(plots[0], "__area_ha")}  '
          f'(Python stores it as _CropRecord__area_ha - private by name-mangling and convention)')

    print('\n=== 6. Data structures: add / update / delete / search ===')
    plots[2].production_kg = 1200                       # harvest arrives
    plots[2].harvested_on = date(2026, 10, 15)
    manager.update(plots[2])
    manager.delete(2)
    print(manager.display())
    print('Search "maize":', [str(r) for r in manager.search('maize')])
    print('Totals:', manager.totals())


# =============================================================================
# 9. ENTRY POINT
# =============================================================================
def main():
    if '--schema' in sys.argv:
        print(SCHEMA_SQL.strip())
        return
    if '--demo' in sys.argv:
        run_demo()
        return
    app = QApplication(sys.argv)
    app.setFont(QFont('Segoe UI', 10))
    window = CropYieldApp()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
