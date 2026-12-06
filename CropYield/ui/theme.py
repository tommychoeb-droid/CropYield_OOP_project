"""Colours and the application stylesheet (one place to restyle the whole app)."""

GREEN_DEEP = "#0d3524"
GREEN_DARK = "#143d2b"
GREEN = "#2f8f5b"
GREEN_HOVER = "#277a4d"
GREEN_LIGHT = "#e3f1e8"
GREEN_SOFT = "#f0f7f2"
AMBER = "#d98a1b"
AMBER_LIGHT = "#fdf1dc"
SLATE = "#6d7a73"
SLATE_LIGHT = "#e8ecea"
BG = "#f3f6f4"
TEXT = "#1b2a23"
MUTED = "#6b7c72"
BORDER = "#dbe5df"
DANGER = "#b3402f"
DANGER_LIGHT = "#f8e4e0"

# chart palette: restrained, agricultural
CHART_COLORS = ["#2f8f5b", "#d98a1b", "#3f7cac", "#8a6d3b", "#7a9e3b", "#a05c7b", "#4c9a96", "#9a8f3a"]

# status text -> (fill, text) used by badges in tables
BADGES = {
    "HARVESTED": ("#dcf0e3", "#1f6b43"),
    "NOT HARVESTED": (AMBER_LIGHT, "#9a5f0a"),
    "AWAITING HARVEST": (AMBER_LIGHT, "#9a5f0a"),
    "HARVESTED - ZERO PRODUCTION": (SLATE_LIGHT, "#4b5750"),
    "Active": ("#dcf0e3", "#1f6b43"),
    "Inactive": (SLATE_LIGHT, "#4b5750"),
    "Open": ("#e0ecf6", "#2b5d86"),
    "Closed": (SLATE_LIGHT, "#4b5750"),
}

STYLE = f"""
* {{ font-family: 'Segoe UI', 'Inter', sans-serif; font-size: 10pt; color: {TEXT}; }}
QMainWindow, QWidget#page, QScrollArea, QWidget#scrollBody {{ background: {BG}; }}
QScrollArea {{ border: none; }}

/* ---------- sidebar ---------- */
QFrame#sidebar {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 {GREEN_DARK}, stop:1 {GREEN_DEEP}); }}
QFrame#sidebar QLabel {{ color: white; background: transparent; }}
QLabel#brand {{ font-size: 17pt; font-weight: 700; }}
QLabel#brandSub {{ color: #8fbfa5; font-size: 8pt; }}
QLabel#navSection {{ color: #6fa88a; font-size: 8pt; font-weight: 700; padding: 14px 20px 4px 20px; }}
QPushButton#nav {{ background: transparent; color: #d3e6da; border: none; text-align: left;
                   padding: 10px 14px; border-radius: 9px; margin: 1px 12px; font-size: 10.5pt; }}
QPushButton#nav:hover {{ background: rgba(255,255,255,0.08); }}
QPushButton#nav:checked {{ background: {GREEN}; color: white; font-weight: 600; }}
QLabel#connStatus {{ color: #9cc3ae; padding: 4px 20px 10px 20px; font-size: 8.5pt; }}

/* ---------- top bar ---------- */
QFrame#topbar {{ background: white; border-bottom: 1px solid {BORDER}; }}
QLabel#crumb {{ font-size: 11pt; font-weight: 600; color: {GREEN_DARK}; }}
QLabel#connChip {{ background: {GREEN_LIGHT}; color: #1f6b43; border-radius: 11px; padding: 4px 12px;
                   font-size: 8.5pt; font-weight: 600; }}
QLabel#demoChip {{ background: {AMBER_LIGHT}; color: #9a5f0a; border-radius: 11px; padding: 4px 12px;
                   font-size: 8.5pt; font-weight: 600; }}

/* ---------- text ---------- */
QLabel#pageTitle {{ font-size: 20pt; font-weight: 700; color: {GREEN_DARK}; }}
QLabel#pageSub {{ color: {MUTED}; }}
QLabel#emptyState {{ color: {MUTED}; font-size: 11pt; padding: 40px; }}
QLabel#sectionTitle {{ font-size: 11.5pt; font-weight: 700; color: {GREEN_DARK}; }}
QLabel#banner {{ background: {AMBER_LIGHT}; color: #7a4a06; border: 1px solid #f0d49b; border-radius: 9px; padding: 9px 14px; }}

/* ---------- cards ---------- */
QFrame#card {{ background: white; border: 1px solid {BORDER}; border-radius: 14px; }}
QFrame#hero {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {GREEN}, stop:1 {GREEN_DARK}); border-radius: 16px; }}
QFrame#hero QLabel {{ background: transparent; color: white; }}
QLabel#heroValue {{ font-size: 40pt; font-weight: 700; }}
QLabel#heroLabel {{ font-size: 11pt; font-weight: 600; color: #d6efe0; }}
QLabel#heroNote {{ font-size: 9pt; color: #bfe0cc; }}
QLabel#cardValue {{ font-size: 22pt; font-weight: 700; color: {GREEN_DARK}; background: transparent; }}
QLabel#cardLabel {{ color: {MUTED}; background: transparent; font-size: 9pt; }}
QLabel#miniValue {{ font-size: 15pt; font-weight: 700; color: {GREEN_DARK}; background: transparent; }}
QLabel#cardIcon {{ background: {GREEN_LIGHT}; border-radius: 10px; }}

/* ---------- inputs ---------- */
QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QDateEdit, QPlainTextEdit {{ background: white; border: 1px solid {BORDER};
        border-radius: 8px; padding: 7px 9px; min-height: 20px; }}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QPlainTextEdit:focus {{ border: 1px solid {GREEN}; }}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button, QSpinBox::up-button, QSpinBox::down-button {{ width: 0px; border: none; }}
QComboBox::drop-down, QDateEdit::drop-down {{ border: none; width: 22px; }}

QPushButton {{ background: white; border: 1px solid {BORDER}; border-radius: 8px; padding: 8px 16px; }}
QPushButton:hover {{ background: {GREEN_LIGHT}; }}
QPushButton:disabled {{ color: #a9b7ae; background: #eef2ef; }}
QPushButton#primary {{ background: {GREEN}; color: white; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: {GREEN_HOVER}; }}
QPushButton#primary:disabled {{ background: #a9c9b8; color: white; }}

/* ---------- segmented filter ---------- */
QPushButton#seg {{ border-radius: 0px; padding: 7px 16px; margin-left: -1px; }}
QPushButton#seg:checked {{ background: {GREEN}; color: white; border: 1px solid {GREEN}; font-weight: 600; }}

/* ---------- tables ---------- */
QTableWidget {{ background: white; alternate-background-color: #f8fbf9; border: 1px solid {BORDER};
        border-radius: 12px; gridline-color: transparent; selection-background-color: {GREEN_LIGHT};
        selection-color: {TEXT}; }}
QTableWidget::item {{ padding-left: 6px; border: none; }}
QHeaderView::section {{ background: {GREEN_SOFT}; color: {GREEN_DARK}; padding: 9px 8px; border: none;
        border-bottom: 1px solid {BORDER}; font-weight: 700; font-size: 9pt; }}
QCheckBox {{ spacing: 7px; }}
QDialog {{ background: {BG}; }}
QGroupBox {{ border: 1px solid {BORDER}; border-radius: 10px; margin-top: 10px; padding-top: 12px; background: white; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; color: {GREEN_DARK}; font-weight: 700; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: #c4d3ca; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QSplitter::handle {{ background: transparent; height: 8px; }}
"""
