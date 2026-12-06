from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton, QStackedWidget,
                             QVBoxLayout, QWidget)

from ui.crops_page import CropsPage
from ui.cycles_page import CyclesPage
from repositories.crop_repository import CropRepository
from ui.dashboard_page import DashboardPage
from ui.farmers_page import FarmersPage
from ui.farms_page import FarmsPage
from ui.harvest_page import HarvestPage
from ui.plots_page import PlotsPage
from ui.reports_page import ReportsPage
from repositories.report_repository import ReportRepository
from ui.widgets import make_icon


class MainWindow(QMainWindow):
    # (section heading or None, label, icon, page factory)
    def __init__(self, registry, production, db_label):
        super().__init__()
        self.setWindowTitle("CropYield | Crop production and yield management")
        self._fit_to_screen()

        root = QWidget()
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(236)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(0, 22, 0, 8)
        side.setSpacing(0)
        brand = QLabel("CropYield")
        brand.setObjectName("brand")
        sub = QLabel("Crop production management")
        sub.setObjectName("brandSub")
        brand.setContentsMargins(20, 0, 0, 0)
        sub.setContentsMargins(20, 0, 0, 10)
        side.addWidget(brand)
        side.addWidget(sub)

        layout = (
            ("OVERVIEW", "Dashboard", "dashboard", DashboardPage(production)),
            ("REGISTRY", "Farmers", "farmers", FarmersPage(registry)),
            (None, "Farms", "farms", FarmsPage(registry)),
            (None, "Plots", "plots", PlotsPage(registry)),
            (None, "Crops", "crops", CropsPage(CropRepository(registry.db))),
            ("PRODUCTION", "Cycles and plantings", "cycles", CyclesPage(production)),
            (None, "Harvests", "harvest", HarvestPage(production)),
            ("ANALYSIS", "Reports", "reports", ReportsPage(ReportRepository(production.db))),
        )
        self.stack = QStackedWidget()
        self.pages = []
        group = QButtonGroup(self)
        group.setExclusive(True)
        for i, (section, name, icon, page) in enumerate(layout):
            if section:
                head = QLabel(section)
                head.setObjectName("navSection")
                side.addWidget(head)
            btn = QPushButton("  " + name)
            btn.setObjectName("nav")
            btn.setCheckable(True)
            btn.setIcon(make_icon(icon, "#e6f3ea", 20))
            btn.setIconSize(QSize(20, 20))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            group.addButton(btn, i)
            side.addWidget(btn)
            self.stack.addWidget(page)
            self.pages.append((name, page))
        group.idClicked.connect(self.show_page)
        side.addStretch()
        status = QLabel("PostgreSQL 18  |  schema cropyield")
        status.setObjectName("connStatus")
        side.addWidget(status)

        main = QVBoxLayout()
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        topbar = QFrame()
        topbar.setObjectName("topbar")
        topbar.setFixedHeight(52)
        tb = QHBoxLayout(topbar)
        tb.setContentsMargins(28, 0, 24, 0)
        self.crumb = QLabel("Dashboard")
        self.crumb.setObjectName("crumb")
        chip = QLabel(f"\u25cf  Connected  |  {db_label}")
        chip.setObjectName("connChip")
        tb.addWidget(self.crumb, 1)
        tb.addWidget(chip)
        main.addWidget(topbar)
        main.addWidget(self.stack, 1)
        main_wrap = QWidget()
        main_wrap.setLayout(main)

        row.addWidget(sidebar)
        row.addWidget(main_wrap, 1)
        self.setCentralWidget(root)
        group.button(0).setChecked(True)
        self.show_page(0)

    def _fit_to_screen(self):
        """Size the window to the screen so nothing is cut off at high Windows display scaling."""
        screen = QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else None
        w, h = (1380, 860)
        if avail:
            w, h = min(w, int(avail.width() * 0.94)), min(h, int(avail.height() * 0.92))
        self.setMinimumSize(980, 600)
        self.resize(w, h)
        if avail:
            self.move(avail.x() + (avail.width() - w) // 2, avail.y() + (avail.height() - h) // 2)

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        self.crumb.setText(self.pages[index][0])
        self.pages[index][1].refresh()
