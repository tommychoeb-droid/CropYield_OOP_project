"""
CropYield - Crop Yield Monitoring System
PROG211 Object-Oriented Programming 1 - Group Project (Agriculture domain)
INTEGRATED VERSION: stores data in the shared CropYield database (DCOMP 114 Database Systems project)

A single-file Python OOP application with a PyQt6 GUI and a PostgreSQL database.
It records crop plots (farmer, crop, area, rainfall, inputs, pests) and, once the
crop is harvested, calculates and assesses the yield in tonnes per hectare.

Install (once):     py -m pip install PyQt6 psycopg2-binary
Run the GUI:        py CropYield.py
Console demo:       py CropYield.py --demo      (objects, inheritance, polymorphism)
Print DB note:      py CropYield.py --schema

Licence: MIT - free to use, study, change and share (see README.md).
"""
from __future__ import annotations

import csv
import json
import os
import sys
from abc import ABC, abstractmethod
from datetime import date
from html import escape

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
        QFrame, QAbstractItemView, QCheckBox, QProgressBar, QGraphicsDropShadowEffect)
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
        if not self.is_harvested or not self.rainfall_mm:
            return None
        return (self.production_kg / self.area_ha) / self.rainfall_mm

    # ---- behaviour --------------------------------------------------------------
    def summary(self):
        return f'{self.water} plot on {self.soil.lower()} soil.'

    def db_values(self):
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
        return RECORD_TYPES.get(water, RainfedRecord)(**fields)

    @classmethod
    def from_row(cls, row):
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
    @abstractmethod
    def assess(self, record: CropRecord) -> str:
        ...

    @staticmethod
    def for_record(record: CropRecord) -> 'YieldAssessment':
        return OrganicAssessment() if record.system == 'Organic' else StandardAssessment()


class StandardAssessment(YieldAssessment):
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
# 5. DATABASE  (Task 7)  -  INTEGRATED VERSION
# =============================================================================
# This version stores everything in the shared Database Systems database
# (crop_yield_db, schema "cropyield"), NOT in a private crop_records table.
# Only this section differs from the original single-table version: the GUI,
# CropRecord and the other domain classes are unchanged, because the repository
# hides the database design (that is the purpose of the repository class).
#
#   one CropRecord  <->  one planting (farmer > farm > plot > season cycle > planting > harvest)
#   reads    : joined SELECT over the normalized tables and the reporting view
#   harvest  : saved through the stored procedure sp_record_harvest (triggers check the rules)
#   delete   : not allowed - the shared database keeps history; the app login has no DELETE right
import re


def load_env_file(path=None):
    """Tiny .env reader (KEY=VALUE per line, '#' comments). Values already in the environment win."""
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    if not os.path.isfile(path):
        return
    with open(path, encoding='utf-8') as handle:
        for line in handle:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, _, value = line.partition('=')
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file()
DEFAULT_PLOT_NAME = 'Main plot'


def default_db_settings():
    return {'host': os.getenv('PGHOST', 'localhost'), 'port': os.getenv('PGPORT', '5432'),
            'dbname': os.getenv('PGDATABASE', 'crop_yield_db'), 'user': os.getenv('PGUSER', 'cropyield_app'),
            'password': os.getenv('PGPASSWORD', ''), 'schema': os.getenv('PGSCHEMA', 'cropyield')}


RECORD_SELECT = """
SELECT cp.planting_id AS id, f.farmer_name, fm.farm_name, d.district_name AS district,
       c.crop_name, cv.variety_name AS variety, s.season_name AS season,
       cp.planting_date, v.harvest_date,
       COALESCE(v.actual_harvested_area_ha, cp.planted_area_ha) AS harvested_area_ha,
       v.harvested_production_kg AS harvested_kg,
       cp.expected_yield_t_ha AS target_t_ha, pc.rainfall_mm,
       p.primary_soil_type AS soil_type, cp.fertilizer_notes AS fertilizer,
       cp.water_management, cp.pest_notes, cp.production_system, cp.planting_notes AS notes
FROM crop_plantings cp
JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
JOIN plots p              ON p.plot_id = pc.plot_id
JOIN farms fm             ON fm.farm_id = p.farm_id
JOIN farmers f            ON f.farmer_id = fm.farmer_id
JOIN districts d          ON d.district_id = p.district_id
JOIN seasons s            ON s.season_id = pc.season_id
JOIN crop_varieties cv    ON cv.variety_id = cp.variety_id
JOIN crops c              ON c.crop_id = cv.crop_id
LEFT JOIN v_crop_planting_status v ON v.planting_id = cp.planting_id
"""


class CropRepository:
    """Persistence for CropRecord objects, on the shared normalized CropYield database."""

    def __init__(self):
        self.conn = None

    # ---- connection ------------------------------------------------------------
    def connect(self, settings):
        if psycopg2 is None:
            raise RuntimeError(INSTALL_HINT)
        self.close()
        schema = settings.get('schema') or 'cropyield'
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', schema):
            raise RuntimeError('The schema name may only contain letters, digits and underscores.')
        try:
            self.conn = psycopg2.connect(host=settings['host'], port=settings['port'], dbname=settings['dbname'],
                                         user=settings['user'], password=settings['password'] or None,
                                         connect_timeout=5, options=f'-c search_path={schema},public')
        except psycopg2.OperationalError as error:
            raise RuntimeError(self._connection_message(error)) from None
        with self.conn.cursor() as cur:
            cur.execute("SELECT to_regclass('v_crop_planting_status') IS NOT NULL")
            found = cur.fetchone()[0]
        self.conn.rollback()
        if not found:
            self.close()
            raise RuntimeError(f'Database "{settings["dbname"]}" does not contain the CropYield schema "{schema}". '
                               'Create it first: run database/sql/01_schema.sql from the Database Systems project.')

    @staticmethod
    def _connection_message(error):
        text = str(error).lower()
        if 'password authentication failed' in text or 'no password supplied' in text:
            return 'Login failed. Check the user name and password (Database settings).'
        if 'does not exist' in text and 'database' in text:
            return 'That database does not exist. The shared database is called crop_yield_db.'
        return 'Cannot reach PostgreSQL. Check that the server is running and the host and port are right.'

    # ---- transaction hooks (a test can override these to roll everything back) ----
    def _begin(self):
        pass

    def _commit(self):
        self.conn.commit()

    def _abort(self):
        self.conn.rollback()

    def rollback(self):
        if self.conn:
            self._abort()

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None

    # ---- turning database errors into sentences a user can act on ---------------
    @staticmethod
    def _friendly(error):
        code = getattr(error, 'pgcode', None) or ''
        diag = getattr(error, 'diag', None)
        constraint = getattr(diag, 'constraint_name', None)
        primary = (getattr(diag, 'message_primary', None) or '').strip()
        if code == '23505':
            return 'A matching record already exists (for example, this planting already has a harvest).'
        if code in ('23503', '23514', 'P0001') and not constraint and primary:
            return primary                              # the database trigger wrote a readable sentence
        if code == '23514':
            return 'The values entered break a data rule (check dates, areas and amounts).'
        if code == '23503':
            return 'This change conflicts with a related record. Reload and try again.'
        if code == '23502':
            return 'A required field is missing.'
        if code == '42501':
            return 'The application login is not allowed to do that.'
        if isinstance(error, psycopg2.OperationalError):
            return 'Cannot reach PostgreSQL. Check that the server is running.'
        return 'The database rejected the request.'

    def _run(self, work):
        """Run work(cursor) in one transaction: commit on success, roll back and raise a plain error on failure."""
        try:
            self._begin()
            with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
                result = work(cur)
            self._commit()
            return result
        except psycopg2.Error as error:
            self._abort()
            raise ValueError(self._friendly(error)) from None
        except Exception:
            self._abort()
            raise

    # ---- finding or creating the parent rows --------------------------------------
    @staticmethod
    def _one(cur, query, params):
        cur.execute(query, params)
        return cur.fetchone()

    def _resolve(self, cur, record):
        """Return (cycle_id, variety_id), creating farmer / farm / plot / season / cycle / crop / variety as needed."""
        district = self._one(cur, 'SELECT district_id FROM districts WHERE lower(district_name) = lower(%s)',
                             (record.district,))
        if not district:
            raise ValueError(f'District "{record.district}" is not in the database list of districts.')

        crop = self._one(cur, 'SELECT crop_id, crop_name, is_active FROM crops WHERE lower(crop_name) = lower(%s)',
                         (record.crop,))
        if crop is None:
            crop = self._one(cur, 'INSERT INTO crops (crop_name) VALUES (%s) RETURNING crop_id, crop_name, TRUE AS is_active',
                             (record.crop,))
        elif not crop['is_active']:
            raise ValueError(f'The crop "{crop["crop_name"]}" is inactive in the shared database. Reactivate it first.')
        variety = self._one(cur, 'SELECT variety_id, variety_name, is_active FROM crop_varieties '
                                 'WHERE crop_id = %s AND lower(variety_name) = lower(%s)', (crop['crop_id'], record.variety))
        if variety is None:
            variety = self._one(cur, 'INSERT INTO crop_varieties (crop_id, variety_name) VALUES (%s, %s) '
                                     'RETURNING variety_id, variety_name, TRUE AS is_active', (crop['crop_id'], record.variety))
        elif not variety['is_active']:
            raise ValueError(f'The variety "{variety["variety_name"]}" is inactive in the shared database.')

        farmer = self._one(cur, 'SELECT farmer_id, is_active FROM farmers WHERE lower(btrim(farmer_name)) = lower(btrim(%s)) '
                                'ORDER BY is_active DESC, farmer_id LIMIT 1', (record.farmer,))
        if farmer is None:
            farmer = self._one(cur, 'INSERT INTO farmers (farmer_name) VALUES (%s) RETURNING farmer_id, TRUE AS is_active',
                               (record.farmer,))
        elif not farmer['is_active']:
            raise ValueError(f'The farmer "{record.farmer}" is inactive in the shared database. Reactivate the farmer first.')
        farm = self._one(cur, 'SELECT farm_id, is_active FROM farms WHERE farmer_id = %s AND lower(btrim(farm_name)) = lower(btrim(%s)) '
                              'ORDER BY is_active DESC, farm_id LIMIT 1', (farmer['farmer_id'], record.farm))
        if farm is None:
            farm = self._one(cur, 'INSERT INTO farms (farmer_id, farm_name) VALUES (%s, %s) RETURNING farm_id, TRUE AS is_active',
                             (farmer['farmer_id'], record.farm))
        elif not farm['is_active']:
            raise ValueError(f'The farm "{record.farm}" is inactive in the shared database. Reactivate the farm first.')

        soil = None if record.soil in ('', 'Mixed / unknown') else record.soil
        plot = self._one(cur, 'SELECT plot_id, is_active, primary_soil_type FROM plots WHERE farm_id = %s AND district_id = %s '
                              'AND lower(btrim(plot_name)) = lower(%s) ORDER BY is_active DESC, plot_id LIMIT 1',
                         (farm['farm_id'], district['district_id'], DEFAULT_PLOT_NAME))
        if plot is None:
            plot = self._one(cur, 'INSERT INTO plots (farm_id, district_id, plot_name, primary_soil_type) VALUES (%s, %s, %s, %s) '
                                  'RETURNING plot_id, TRUE AS is_active, primary_soil_type',
                             (farm['farm_id'], district['district_id'], DEFAULT_PLOT_NAME, soil))
        elif not plot['is_active']:
            raise ValueError('The plot for this farm is inactive in the shared database. Reactivate it first.')
        elif plot['primary_soil_type'] is None and soil:
            cur.execute('UPDATE plots SET primary_soil_type = %s WHERE plot_id = %s', (soil, plot['plot_id']))

        year = re.search(r'(19|20)\d\d', record.season)
        season = self._one(cur, 'SELECT season_id FROM seasons WHERE lower(btrim(season_name)) = lower(btrim(%s)) '
                                'ORDER BY (season_year = %s) DESC, season_id LIMIT 1',
                           (record.season, int(year.group(0)) if year else record.planted.year))
        if season is None:
            season = self._one(cur, 'INSERT INTO seasons (season_name, season_year) VALUES (%s, %s) RETURNING season_id',
                               (record.season, int(year.group(0)) if year else record.planted.year))

        cycle = self._one(cur, 'SELECT cycle_id, cycle_start_date, cycle_end_date, rainfall_mm FROM production_cycles '
                               'WHERE plot_id = %s AND season_id = %s ORDER BY cycle_start_date DESC, cycle_id DESC LIMIT 1',
                          (plot['plot_id'], season['season_id']))
        last_day = record.harvested_on or record.planted
        if cycle is None:
            cycle = self._one(cur, 'INSERT INTO production_cycles (plot_id, season_id, cycle_start_date, rainfall_mm) '
                                   'VALUES (%s, %s, %s, %s) RETURNING cycle_id',
                              (plot['plot_id'], season['season_id'], record.planted, record.rainfall_mm))
        else:
            end = cycle['cycle_end_date']
            if end is not None and last_day > end:
                raise ValueError(f'The dates fall after the end of this farm\'s {record.season} cycle ({end:%d %b %Y}).')
            if record.planted < cycle['cycle_start_date']:
                cur.execute('UPDATE production_cycles SET cycle_start_date = %s WHERE cycle_id = %s',
                            (record.planted, cycle['cycle_id']))
            if record.rainfall_mm is not None and cycle['rainfall_mm'] is None:
                cur.execute('UPDATE production_cycles SET rainfall_mm = %s WHERE cycle_id = %s',
                            (record.rainfall_mm, cycle['cycle_id']))
        return cycle['cycle_id'], variety['variety_id']

    @staticmethod
    def _planting_values(record, cycle_id, variety_id):
        return (cycle_id, variety_id, record.planted, record.area_ha, record.target_t_ha, record.water, record.system,
                record.fertilizer, record.pest_notes, record.notes)

    @staticmethod
    def _record_harvest(cur, planting_id, record):
        if record.harvested_on is None:
            raise ValueError('Enter the harvest date together with the production.')
        cur.execute('CALL sp_record_harvest(%s::bigint, %s::date, %s::numeric, %s::numeric, %s::text)',
                    (planting_id, record.harvested_on, record.area_ha, record.production_kg, None))

    # ---- the five operations the GUI uses ----------------------------------------------
    def add(self, record):
        def work(cur):
            cycle_id, variety_id = self._resolve(cur, record)
            row = self._one(cur, """INSERT INTO crop_plantings (cycle_id, variety_id, planting_date, planted_area_ha,
                                       expected_yield_t_ha, water_management, production_system,
                                       fertilizer_notes, pest_notes, planting_notes)
                                    VALUES (%s, %s, %s, %s, %s, %s, %s, NULLIF(btrim(%s), ''), NULLIF(btrim(%s), ''),
                                            NULLIF(btrim(%s), '')) RETURNING planting_id""",
                            self._planting_values(record, cycle_id, variety_id))
            if record.production_kg is not None:
                self._record_harvest(cur, row['planting_id'], record)
            return row['planting_id']
        return self._run(work)

    def update(self, record):
        def work(cur):
            current = self._one(cur, 'SELECT cp.planting_id, cp.planted_area_ha, v.harvest_date, '
                                     'v.actual_harvested_area_ha, v.harvested_production_kg '
                                     'FROM crop_plantings cp LEFT JOIN v_crop_planting_status v ON v.planting_id = cp.planting_id '
                                     'WHERE cp.planting_id = %s', (record.id,))
            if current is None:
                raise ValueError('Record not found - reload the list.')
            already = current['harvested_production_kg'] is not None
            if already:
                same = (record.production_kg is not None and float(current['harvested_production_kg']) == record.production_kg
                        and record.harvested_on == current['harvest_date']
                        and float(current['actual_harvested_area_ha']) == record.area_ha)
                if not same:
                    raise ValueError('A recorded harvest cannot be changed. The shared database keeps each harvest exactly '
                                     'as it was recorded. You can still edit the other fields of this record.')
            cycle_id, variety_id = self._resolve(cur, record)
            area = float(current['planted_area_ha']) if already else record.area_ha
            cur.execute("""UPDATE crop_plantings SET cycle_id = %s, variety_id = %s, planting_date = %s, planted_area_ha = %s,
                              expected_yield_t_ha = %s, water_management = %s, production_system = %s,
                              fertilizer_notes = NULLIF(btrim(%s), ''), pest_notes = NULLIF(btrim(%s), ''),
                              planting_notes = NULLIF(btrim(%s), '')
                           WHERE planting_id = %s""",
                        (cycle_id, variety_id, record.planted, area, record.target_t_ha, record.water, record.system,
                         record.fertilizer, record.pest_notes, record.notes, record.id))
            if not already and record.production_kg is not None:
                self._record_harvest(cur, record.id, record)
        self._run(work)

    def delete(self, record_id):
        raise ValueError('Records are not deleted from the shared CropYield database: harvests, reports and totals depend '
                         'on them, and the application login has no DELETE right. Edit the record instead.')

    def fetch_all(self):
        rows = self._run(lambda cur: (cur.execute(RECORD_SELECT + ' ORDER BY cp.planting_id DESC'), cur.fetchall())[1])
        return [CropRecord.from_row(row) for row in rows]

    def crop_summary(self):
        def work(cur):
            cur.execute("""
                SELECT c.crop_name,
                       COUNT(*)                                                   AS plots,
                       COUNT(v.harvested_production_kg)                           AS harvested_plots,
                       SUM(COALESCE(v.actual_harvested_area_ha, cp.planted_area_ha)) AS area_ha,
                       COALESCE(SUM(v.harvested_production_kg), 0) / 1000         AS tonnes,
                       (SUM(v.harvested_production_kg) / 1000) /
                         NULLIF(SUM(v.actual_harvested_area_ha) FILTER (WHERE v.harvested_production_kg IS NOT NULL), 0) AS avg_yield
                FROM crop_plantings cp
                JOIN crop_varieties cv ON cv.variety_id = cp.variety_id
                JOIN crops c ON c.crop_id = cv.crop_id
                LEFT JOIN v_crop_planting_status v ON v.planting_id = cp.planting_id
                GROUP BY c.crop_name ORDER BY c.crop_name""")
            return [dict(row) for row in cur.fetchall()]
        return self._run(work)


# =============================================================================
# 6. FORMS / DIALOGS  (Task 1)
# =============================================================================
# Colour palette shared by the stylesheet and a few inline styles
GREEN_DARK, GREEN, GOLD, MUTED = "#155D37", "#148f8d", '#e0a526', '#6b7d73'


def py_date(qdate):
    return date(qdate.year(), qdate.month(), qdate.day())


def make_button(text, handler=None, variant=None, tip=None):
    button = QPushButton(text)
    if variant:
        button.setProperty('variant', variant)       # picked up by the stylesheet
    if handler:
        button.clicked.connect(handler)
    if tip:
        button.setToolTip(tip)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def make_card(title=None):
    card = QFrame()
    card.setObjectName('card')
    body = QVBoxLayout(card)
    body.setContentsMargins(18, 16, 18, 16)
    body.setSpacing(10)
    if title:
        heading = QLabel(title)
        heading.setStyleSheet(f'font-size:15px;font-weight:bold;color:{GREEN_DARK}')
        body.addWidget(heading)
    return card, body


def make_section(title):
    box = QGroupBox(title)
    form = QFormLayout(box)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    form.setVerticalSpacing(10)
    form.setHorizontalSpacing(14)
    return box, form


class RecordDialog(QDialog):

    def __init__(self, parent=None, record=None):
        super().__init__(parent)
        self.record = record
        self.result_record = None
        self.setWindowTitle('Edit crop record' if record else 'New crop record')
        self.setMinimumWidth(880)
        self.w = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 18)
        outer.setSpacing(12)
        title = QLabel('  Edit crop record' if record else '  New crop record')
        title.setStyleSheet(f'font-size:21px;font-weight:bold;color:{GREEN_DARK}')
        outer.addWidget(title)
        subtitle = QLabel('Fields marked * are required. Yield is calculated automatically once the harvest is recorded.')
        subtitle.setStyleSheet(f'color:{MUTED}')
        outer.addWidget(subtitle)

        farm_box, farm = make_section('1   Farm & crop')
        field_box, field = make_section('2   Field conditions & inputs')
        harvest_box, harvest = make_section('3   Harvest')
        notes_box, notes = make_section('4   Field notes')

        self.w['farmer'] = self.add_line(farm, 'Farmer name *')
        self.w['farm'] = self.add_line(farm, 'Farm / plot name *')
        self.w['district'] = self.add_combo(farm, 'District *', DISTRICTS)
        self.w['crop'] = self.add_combo(farm, 'Crop *', CROPS, editable=True)
        self.w['variety'] = self.add_line(farm, 'Variety * (e.g. NERICA-L19)')
        self.w['season'] = self.add_combo(farm, 'Season *', SEASONS, editable=True)
        self.w['planted'] = self.add_date(farm, 'Planting date *')

        self.w['area'] = self.add_number(field, 'Harvested area (ha) *', 0.001, 100000, 3)
        self.w['target'] = self.add_number(field, 'Target yield (t/ha)', 0, 10000, 3)
        self.w['rain'] = self.add_number(field, 'Season rainfall (mm)', 0, 100000, 1)
        self.w['soil'] = self.add_combo(field, 'Soil type', SOILS, editable=True)
        self.w['water'] = self.add_combo(field, 'Water management', WATER_METHODS)
        self.w['system'] = self.add_combo(field, 'Production system', SYSTEMS)
        self.w['fertilizer'] = self.add_line(field, 'Fertilizer / manure')
        self.w['pests'] = self.add_line(field, 'Pests / diseases seen')

        self.harvest_check = QCheckBox('Harvest has been completed')
        harvest.addRow(self.harvest_check)
        self.w['harvestdate'] = self.add_date(harvest, 'Harvest date')
        self.w['production'] = self.add_number(harvest, 'Total harvested (kg)', 0, 1e9, 2)
        harvest_hint = QLabel('Enter 0 kg if the crop failed completely. '
                              'Leave the box unticked while the crop is still growing.')
        harvest_hint.setWordWrap(True)
        harvest_hint.setStyleSheet(f'color:{MUTED}')
        harvest.addRow(harvest_hint)
        self.harvest_check.toggled.connect(self.toggle_harvest)
        self.toggle_harvest(False)

        self.w['notes'] = QTextEdit()
        self.w['notes'].setMinimumHeight(90)
        self.w['notes'].setPlaceholderText('Planting method, weeding dates, weather events, observations...')
        notes.addRow(self.w['notes'])
        formula = QLabel('Yield (t/ha) = tonnes harvested ÷ hectares harvested.')
        formula.setStyleSheet(f'color:{MUTED}')
        notes.addRow(formula)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        grid.addWidget(farm_box, 0, 0)
        grid.addWidget(field_box, 0, 1)
        grid.addWidget(harvest_box, 1, 0)
        grid.addWidget(notes_box, 1, 1)
        outer.addLayout(grid)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText('Save record')
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setProperty('variant', 'secondary')
        buttons.accepted.connect(self.validate)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)
        if record:
            self.load_record(record)

    # ---- small widget factories (each adds a labelled row to the given form) ------
    def add_line(self, form, label):
        widget = QLineEdit()
        form.addRow(label, widget)
        return widget

    def add_combo(self, form, label, items, editable=False):
        widget = QComboBox()
        widget.addItems(items)
        widget.setEditable(editable)
        form.addRow(label, widget)
        return widget

    def add_number(self, form, label, minimum, maximum, decimals):
        widget = QDoubleSpinBox()
        widget.setRange(minimum, maximum)
        widget.setDecimals(decimals)
        widget.setGroupSeparatorShown(True)
        form.addRow(label, widget)
        return widget

    def add_date(self, form, label):
        widget = QDateEdit(QDate.currentDate())
        widget.setCalendarPopup(True)
        widget.setDisplayFormat('dd MMM yyyy')
        form.addRow(label, widget)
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

    def __init__(self, parent, settings):
        super().__init__(parent)
        self.setWindowTitle('Database settings')
        self.setMinimumWidth(440)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 18)
        outer.setSpacing(12)
        title = QLabel('🗄  PostgreSQL connection')
        title.setStyleSheet(f'font-size:19px;font-weight:bold;color:{GREEN_DARK}')
        outer.addWidget(title)
        note = QLabel('Connects to the shared CropYield database (crop_yield_db, schema cropyield). '
                      'The password is used for this session only and is never saved.')
        note.setWordWrap(True)
        note.setStyleSheet(f'color:{MUTED}')
        outer.addWidget(note)

        form = QFormLayout()
        form.setVerticalSpacing(10)
        self.fields = {}
        for key, label in (('host', 'Host'), ('port', 'Port'), ('dbname', 'Database'),
                           ('user', 'User'), ('password', 'Password')):
            edit = QLineEdit(str(settings.get(key, '')))
            if key == 'password':
                edit.setEchoMode(QLineEdit.EchoMode.Password)
            self.fields[key] = edit
            form.addRow(label, edit)
        outer.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Connect')
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setProperty('variant', 'secondary')
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

    def values(self):
        return {key: (edit.text() if key == 'password' else edit.text().strip())
                for key, edit in self.fields.items()}


# =============================================================================
# 7. MAIN WINDOW  (Task 1)
# =============================================================================
APP_STYLE = """
QMainWindow, QDialog { background:#f3f6f1; }
QWidget { color:#1d2b24; font-size:13px; }
QLabel { background:transparent; }
QToolTip { background:#14452f; color:white; border:0; padding:6px; }

QFrame#header { background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #14452f, stop:1 #1f7a4d);
                border-radius:14px; }
QFrame#card   { background:white; border:1px solid #dfe7e0; border-radius:12px; }
QFrame#tip    { background:#fff6dc; border:1px solid #f0d98c; border-radius:10px; }

QGroupBox { background:white; border:1px solid #dfe7e0; border-radius:12px;
            margin-top:16px; padding:18px 12px 12px 12px; font-weight:bold; color:#14452f; }
QGroupBox::title { subcontrol-origin:margin; left:14px; padding:0 8px; background:#f3f6f1; }
QGroupBox QLabel, QCheckBox { font-weight:normal; }

QTabWidget::pane { border:0; background:transparent; }
QTabBar::tab { background:transparent; color:#6b7d73; font-weight:bold; padding:10px 24px;
               margin-right:4px; border-bottom:3px solid transparent; }
QTabBar::tab:selected { color:#14452f; border-bottom:3px solid #e0a526; }
QTabBar::tab:hover:!selected { color:#1f7a4d; }

QPushButton { background:#1f7a4d; color:white; border:0; border-radius:8px;
              padding:9px 18px; font-weight:bold; }
QPushButton:hover { background:#27935c; }
QPushButton:pressed { background:#16603c; }
QPushButton:disabled { background:#b7c7bd; }
QPushButton[variant="secondary"] { background:white; color:#1f7a4d; border:1px solid #1f7a4d; }
QPushButton[variant="secondary"]:hover { background:#e6f2ea; }
QPushButton[variant="danger"] { background:white; color:#c0392b; border:1px solid #c0392b; }
QPushButton[variant="danger"]:hover { background:#fbe9e7; }
QPushButton[variant="ghost"] { background:rgba(255,255,255,18%); color:white; border:1px solid rgba(255,255,255,50%); }
QPushButton[variant="ghost"]:hover { background:rgba(255,255,255,30%); }

QLineEdit, QComboBox, QDoubleSpinBox, QDateEdit, QTextEdit {
    background:white; border:1px solid #cfdad2; border-radius:6px; padding:6px 8px;
    selection-background-color:#1f7a4d; }
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTextEdit:focus {
    border:1px solid #1f7a4d; }
QLineEdit:disabled, QDoubleSpinBox:disabled, QDateEdit:disabled { background:#eef2ef; color:#98a79e; }
QCheckBox { spacing:8px; }

QTableWidget { background:white; alternate-background-color:#f7faf7; border:1px solid #dfe7e0;
               border-radius:10px; selection-background-color:#cfe8d7; selection-color:#14452f; }
QTableWidget::item { padding:4px 8px; }
QHeaderView::section { background:#14452f; color:white; padding:10px 8px; border:0; font-weight:bold; }

QProgressBar { background:#e6efe8; border:0; border-radius:6px; }
QProgressBar::chunk { border-radius:6px;
    background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #e0a526, stop:1 #1f7a4d); }

QStatusBar { background:white; color:#6b7d73; }
"""

# The nine Digital Public Goods indicators and how this app meets each (tuple = immutable)
DPG_POINTS = (
    ('1   SDG relevance', 'Supports SDG 2 (Zero Hunger) through better agricultural productivity data.'),
    ('2   Open licensing', 'Released under the MIT licence: free to use, study, change and share.'),
    ('3   Clear ownership', 'Owned and maintained by the project group (see README).'),
    ('4   Platform independence', 'Python, PyQt6 and PostgreSQL are open source and run on Windows, Linux and macOS.'),
    ('5   Documentation', 'README, SQL schema, sample usage and a project report.'),
    ('6   Data extraction', 'One-click export to open formats (CSV and JSON) from a standard SQL database.'),
    ('7   Privacy', 'Stores only farm and farmer names. Database passwords are never saved to disk.'),
    ('8   Standards & best practice', 'Parameterised SQL, input validation, commented code and OOP design.'),
    ('9   Do no harm', 'Validation and no sensitive personal data. Assessments are a guide, not a command.'),
)

NO_SELECTION = f'<span style="color:{MUTED}">Select a record in the table to see its yield assessment.</span>'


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
    table.setShowGrid(False)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    table.horizontalHeader().setStretchLastSection(True)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(36)
    return table


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget() is not None:
            item.widget().deleteLater()


def make_metric_card(title, accent):
    card = QFrame()
    card.setObjectName('card')
    row = QHBoxLayout(card)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(0)
    edge = QFrame()
    edge.setFixedWidth(7)
    edge.setStyleSheet(f'background:{accent};border:0;border-top-left-radius:12px;border-bottom-left-radius:12px')
    row.addWidget(edge)
    body = QVBoxLayout()
    body.setContentsMargins(16, 14, 16, 14)
    body.setSpacing(2)
    caption = QLabel(title)
    caption.setStyleSheet(f'color:{MUTED};font-size:11px;font-weight:bold')
    value = QLabel('—')
    value.setStyleSheet(f'color:{GREEN_DARK};font-size:30px;font-weight:bold')
    hint = QLabel('')
    hint.setStyleSheet(f'color:{MUTED};font-size:12px')
    body.addWidget(caption)
    body.addWidget(value)
    body.addWidget(hint)
    row.addLayout(body)
    shadow = QGraphicsDropShadowEffect(card)
    shadow.setBlurRadius(18)
    shadow.setOffset(0, 3)
    shadow.setColor(QColor(20, 70, 45, 50))
    card.setGraphicsEffect(shadow)
    return card, value, hint


class CropYieldApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.repo = CropRepository()
        self.manager = RecordManager()
        self.db_settings = default_db_settings()
        self.visible = []                    # records currently shown in the table
        self.setWindowTitle('CropYield | Crop Yield Monitoring System')
        self.resize(1320, 820)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 16, 20, 10)
        layout.setSpacing(12)
        layout.addWidget(self.build_header())
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.addTab(self.build_dashboard(), '  Dashboard')
        self.tabs.addTab(self.build_records_tab(), '🌾  Crop records')
        self.tabs.addTab(self.build_about_tab(), 'ℹ  About && DPG')
        layout.addWidget(self.tabs, 1)
        self.setCentralWidget(root)
        self.statusBar().showMessage('Ready')
        self.connect_db()

    # ---- building the screens -----------------------------------------------------
    def build_header(self):
        header = QFrame()
        header.setObjectName('header')
        row = QHBoxLayout(header)
        row.setContentsMargins(26, 16, 22, 16)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        name = QLabel('🌾  CropYield')
        name.setStyleSheet('color:white;font-size:27px;font-weight:bold')
        tagline = QLabel('Crop yield monitoring  •  field records  •  harvest productivity')
        tagline.setStyleSheet('color:#bfe3cc;font-size:12px')
        titles.addWidget(name)
        titles.addWidget(tagline)
        row.addLayout(titles)
        row.addStretch()
        self.status = QLabel()
        self.status.setStyleSheet('color:white;background:rgba(255,255,255,18%);'
                                  'padding:7px 14px;border-radius:15px')
        self.set_status(False, 'Connecting...')
        row.addWidget(self.status)
        row.addWidget(make_button('Database settings', self.open_settings, 'ghost'))
        return header

    def set_status(self, connected, text):
        dot = '#7dffa8' if connected else '#ff8a80'
        self.status.setText(f'<span style="color:{dot}">●</span>&nbsp; {text}')

    def build_dashboard(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(14)
        heading = QLabel('Farm overview')
        heading.setStyleSheet(f'font-size:22px;font-weight:bold;color:{GREEN_DARK}')
        layout.addWidget(heading)
        sub = QLabel('Monitor field records and compare crop productivity across seasons.')
        sub.setStyleSheet(f'color:{MUTED}')
        layout.addWidget(sub)

        cards = QHBoxLayout()
        cards.setSpacing(14)
        self.metrics = {}
        for key, title, accent in (('records', '  CROP RECORDS', GREEN),
                                   ('harvested', '  HARVESTS RECORDED', GOLD),
                                   ('tonnes', '  TOTAL PRODUCTION (TONNES)', '#2e86ab'),
                                   ('avg_yield', '  AVERAGE YIELD (T/HA)', '#8e5ea2')):
            card, value, hint = make_metric_card(title, accent)
            self.metrics[key] = (value, hint)
            cards.addWidget(card)
        layout.addLayout(cards)

        lower = QHBoxLayout()
        lower.setSpacing(14)
        progress_card, progress_body = make_card('Harvest progress by crop')
        self.progress_layout = QVBoxLayout()
        self.progress_layout.setSpacing(6)
        progress_body.addLayout(self.progress_layout)
        progress_hint = QLabel('Each bar shows how many plots of that crop have a recorded harvest.')
        progress_hint.setWordWrap(True)
        progress_hint.setStyleSheet(f'color:{MUTED};font-size:12px')
        progress_body.addWidget(progress_hint)
        progress_body.addStretch()
        lower.addWidget(progress_card, 2)

        table_card, table_body = make_card('Productivity by crop (harvested plots, weighted by area)')
        self.crop_table = make_table(['Crop', 'Plots', 'Harvested', 'Area ha', 'Tonnes', 'Yield t/ha'])
        self.crop_table.setStyleSheet('QTableWidget{border:0}')
        table_body.addWidget(self.crop_table)
        lower.addWidget(table_card, 3)
        layout.addLayout(lower, 1)

        tip = QFrame()
        tip.setObjectName('tip')
        tip_row = QVBoxLayout(tip)
        tip_row.setContentsMargins(16, 10, 16, 10)
        note = QLabel('💡  Yield = harvested production (tonnes) ÷ harvested area (hectares). Compare like with like: '
                      'a good cassava yield is not comparable with a good rice yield.')
        note.setWordWrap(True)
        tip_row.addWidget(note)
        layout.addWidget(tip)
        return page

    def build_records_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(12)

        bar = QHBoxLayout()
        bar.setSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText('🔍  Search by farmer, farm, crop, variety, district or season')
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumHeight(38)
        self.search.textChanged.connect(self.refresh_table)
        bar.addWidget(self.search, 1)
        bar.addWidget(make_button('＋  Add record', self.add_record, tip='Record a new crop plot'))
        bar.addWidget(make_button('Edit', self.edit_record, 'secondary',
                                  'Edit the selected record (or double-click a row)'))
        bar.addWidget(make_button('Delete', self.delete_record, 'danger', 'Delete the selected record'))
        bar.addWidget(make_button('Reload', self.reload_from_db, 'secondary', 'Re-read the records from PostgreSQL'))
        bar.addWidget(make_button('Export', self.export_records, 'secondary',
                                  'Export the listed records as CSV or JSON'))
        layout.addLayout(bar)

        self.table = make_table(['ID', 'Farmer', 'Farm', 'District', 'Crop', 'Season', 'Water',
                                 'Area ha', 'Harvest kg', 'Actual t/ha', 'Target t/ha', 'Status vs target'])
        self.table.itemSelectionChanged.connect(self.show_assessment)
        self.table.doubleClicked.connect(lambda _index: self.edit_record())
        layout.addWidget(self.table, 1)

        card, body = make_card('Selected plot')
        self.assessment = QLabel(NO_SELECTION)
        self.assessment.setTextFormat(Qt.TextFormat.RichText)
        self.assessment.setWordWrap(True)
        body.addWidget(self.assessment)
        layout.addWidget(card)
        return page

    def build_about_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(14)
        heading = QLabel('About CropYield')
        heading.setStyleSheet(f'font-size:22px;font-weight:bold;color:{GREEN_DARK}')
        layout.addWidget(heading)
        intro, intro_body = make_card()
        text = QLabel('CropYield helps extension officers, cooperatives and smallholder farmers keep simple, '
                      'comparable yield records so that decisions on seed, inputs and planting dates are based '
                      'on evidence. It is built to the nine indicators of the Digital Public Goods Standard:')
        text.setWordWrap(True)
        intro_body.addWidget(text)
        layout.addWidget(intro)

        grid = QGridLayout()
        grid.setSpacing(12)
        for index, (title, description) in enumerate(DPG_POINTS):
            card, body = make_card(title)
            label = QLabel(description)
            label.setWordWrap(True)
            label.setStyleSheet(f'color:{MUTED}')
            body.addWidget(label)
            body.addStretch()
            grid.addWidget(card, index // 3, index % 3)
        layout.addLayout(grid)

        tip = QFrame()
        tip.setObjectName('tip')
        tip_row = QVBoxLayout(tip)
        tip_row.setContentsMargins(16, 10, 16, 10)
        caution = QLabel('⚠  Recorded associations (for example rainfall and yield) do not prove cause and effect.')
        caution.setWordWrap(True)
        tip_row.addWidget(caution)
        layout.addWidget(tip)
        layout.addStretch()
        return page

    # ---- database connection --------------------------------------------------------
    def connect_db(self):
        try:
            self.repo.connect(self.db_settings)
        except Exception as error:
            self.set_status(False, 'Database not connected')
            QMessageBox.critical(
                self, 'Database connection failed',
                f'{error}\n\nCheck that PostgreSQL is running, then click "Database settings" '
                'to enter the correct host, user and password.')
            return False
        self.set_status(True, 'PostgreSQL connected')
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

    @staticmethod
    def status_of(record):
        pct = record.vs_target_pct
        if not record.is_harvested:
            return 'Growing', '#dcebfa'
        if pct is None:
            return 'Harvested · no target', '#eceff1'
        if pct >= 100:
            return f'{pct:.0f}% · on target', '#d4efdc'
        if pct >= 80:
            return f'{pct:.0f}% · slightly below', '#fff1c9'
        return f'{pct:.0f}% · well below', '#f9d6d6'

    def refresh_table(self):
        self.visible = self.manager.search(self.search.text())
        self.table.setRowCount(0)
        for r in self.visible:
            row = self.table.rowCount()
            self.table.insertRow(row)
            status, colour = self.status_of(r)
            values = (r.id, r.farmer, r.farm, r.district, r.crop, r.season, r.water, f'{r.area_ha:,.3f}',
                      f'{r.production_kg:,.1f}' if r.is_harvested else '—',
                      f'{r.actual_t_ha:.3f}' if r.is_harvested else '—',
                      f'{r.target_t_ha:.3f}' if r.target_t_ha is not None else '—',
                      status)
            for col, value in enumerate(values):
                set_cell(self.table, row, col, value, right=col in (0, 7, 8, 9, 10),
                         background=colour if col == 11 else None)
        self.assessment.setText(NO_SELECTION)

    def refresh_dashboard(self):
        totals = self.manager.totals()
        count = totals['records']
        share = totals['harvested'] / count * 100 if count else 0
        average = totals['avg_yield']
        for key, value_text, hint_text in (
                ('records', str(count), 'plots being monitored'),
                ('harvested', str(totals['harvested']), f'{share:.0f}% of all plots'),
                ('tonnes', f"{totals['tonnes']:,.2f}", 'harvested in total'),
                ('avg_yield', '—' if average is None else f'{average:.2f}', 'weighted by area')):
            value, hint = self.metrics[key]
            value.setText(value_text)
            hint.setText(hint_text)

        clear_layout(self.progress_layout)
        self.crop_table.setRowCount(0)
        try:
            rows = self.repo.crop_summary()
        except Exception as error:
            self.repo.rollback()
            QMessageBox.warning(self, 'Dashboard error', str(error))
            return
        if not rows:
            empty = QLabel('No records yet. Open the "Crop records" tab and add your first plot.')
            empty.setWordWrap(True)
            empty.setStyleSheet(f'color:{MUTED}')
            self.progress_layout.addWidget(empty)
        for row_data in rows:
            self.add_progress_row(row_data['crop_name'], row_data['harvested_plots'], row_data['plots'])
            row = self.crop_table.rowCount()
            self.crop_table.insertRow(row)
            area = float(row_data['area_ha'] or 0)
            avg = row_data['avg_yield']
            for col, value in enumerate((row_data['crop_name'], row_data['plots'], row_data['harvested_plots'],
                                         f'{area:,.2f}', f"{float(row_data['tonnes']):,.2f}",
                                         '—' if avg is None else f'{float(avg):.2f}')):
                set_cell(self.crop_table, row, col, value, right=col > 0)

    def add_progress_row(self, crop, harvested, plots):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(10)
        name = QLabel(crop)
        name.setMinimumWidth(100)
        name.setStyleSheet('font-weight:bold')
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(round(harvested / plots * 100) if plots else 0)
        bar.setTextVisible(False)
        bar.setFixedHeight(12)
        count = QLabel(f'{harvested} of {plots}')
        count.setMinimumWidth(60)
        count.setStyleSheet(f'color:{MUTED}')
        layout.addWidget(name)
        layout.addWidget(bar, 1)
        layout.addWidget(count)
        self.progress_layout.addWidget(row)

    def selected_record(self, warn=True):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.visible):
            if warn:
                QMessageBox.information(self, 'Select a record', 'Select a crop record in the table first.')
            return None
        return self.visible[row]

    def show_assessment(self):
        record = self.selected_record(warn=False)
        if not record:
            return
        verdict = YieldAssessment.for_record(record).assess(record)
        lines = [
            f'<span style="font-size:16px;font-weight:bold;color:{GREEN_DARK}">'
            f'{escape(record.crop)} · {escape(record.variety)}</span>&nbsp;&nbsp;'
            f'<span style="color:{MUTED}">{escape(record.farmer)} — {escape(record.farm)}, '
            f'{escape(record.district)}</span>',
            escape(verdict),
            f'<span style="color:{MUTED}">{escape(record.summary())}</span>',
        ]
        facts = [f'Growing period: <b>{record.growing_days}</b> days']
        if record.rain_use_efficiency is not None:
            facts.append(f'Rain-use efficiency: <b>{record.rain_use_efficiency:.2f}</b> kg/ha per mm of rain')
        lines.append('  ·  '.join(facts))
        self.assessment.setText('<br>'.join(lines))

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
        print('The integrated version uses the shared Database Systems schema.\n'
              'Create it with database/sql/01_schema.sql (Database Systems project), then run the app.')
        return
    if '--demo' in sys.argv:
        run_demo()
        return
    app = QApplication(sys.argv)
    app.setFont(QFont('Segoe UI', 10))
    app.setStyleSheet(APP_STYLE)
    window = CropYieldApp()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
