"""READ-ONLY check: builds every screen against your real database and loads its data.
Writes nothing. Needs your .env (same as the app).   Run:  uv run python tests/smoke_ui.py"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtWidgets import QApplication

from config.settings import DbSettings
from database.connection import Database
from repositories.production_repository import ProductionRepository
from repositories.registry_repository import RegistryRepository
from ui.main_window import MainWindow
from ui.theme import STYLE

app = QApplication([])
app.setStyleSheet(STYLE)
db = Database(DbSettings.from_env())
db.connect()
reg, prod = RegistryRepository(db), ProductionRepository(db)
win = MainWindow(reg, prod, "smoke test")
win.show()
for i, (name, page) in enumerate(win.pages):
    win.show_page(i)
    app.processEvents()
    print(f"  page loaded: {name}")

bundle = prod.dashboard_bundle()
k = bundle["kpi"]
assert k["plantings"] == k["pending"] + k["harvested"] + k["zero_production"], "status counts do not add up"
by_crop_kg = sum(float(r["tonnes"]) for r in bundle["by_crop"]) * 1000
assert abs(by_crop_kg - float(k["production_kg"])) < 0.01, "crop totals differ from production total"
print(f"Dashboard figures are consistent: {k['plantings']} plantings = {k['pending']} awaiting + "
      f"{k['harvested']} harvested + {k['zero_production']} zero-production.")
print("UI smoke test passed (read-only).")
db.close()
