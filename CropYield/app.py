"""CropYield entry point.   Run:  uv run python app.py"""
import logging
import sys
from logging.handlers import RotatingFileHandler

from PyQt6.QtWidgets import QApplication, QMessageBox

from config.settings import LOG_DIR, DbSettings
from database.connection import Database
from database.exceptions import AppError
from repositories.production_repository import ProductionRepository
from repositories.registry_repository import RegistryRepository
from ui.main_window import MainWindow
from ui.theme import STYLE


def setup_logging():
    LOG_DIR.mkdir(exist_ok=True)
    handler = RotatingFileHandler(LOG_DIR / "cropyield.log", maxBytes=500_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])


def main():
    setup_logging()
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    settings = DbSettings.from_env()
    db = Database(settings)
    while True:                                   # offer Retry instead of crashing
        try:
            db.connect()
            break
        except AppError as exc:
            box = QMessageBox(QMessageBox.Icon.Critical, "Cannot connect", exc.user_message,
                              QMessageBox.StandardButton.Retry | QMessageBox.StandardButton.Close)
            if box.exec() != QMessageBox.StandardButton.Retry:
                return 1
    window = MainWindow(RegistryRepository(db), ProductionRepository(db), f"{settings.dbname} as {settings.user}")
    window.show()
    code = app.exec()
    db.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
