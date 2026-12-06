"""Shared UI building blocks: tables, safe execution, and the list-page base class."""
from __future__ import annotations

import logging

from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import (QAbstractItemView, QCheckBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                             QMessageBox, QPushButton, QStyle, QStyledItemDelegate, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

from database.exceptions import AppError
from ui import theme

log = logging.getLogger("cropyield.ui")


def run_safely(parent, fn, title="Action not completed"):
    """Run fn(); show a friendly dialog on failure. Returns (ok, result)."""
    try:
        return True, fn()
    except AppError as exc:
        QMessageBox.warning(parent, title, exc.user_message)
    except Exception:  # unexpected bug: log the detail, show a calm message
        log.exception("Unexpected error")
        QMessageBox.critical(parent, title, "An unexpected error occurred. Details were saved to the log file.")
    return False, None


class BadgeDelegate(QStyledItemDelegate):
    """Paints the cell text as a coloured pill (status badge). Colours come from theme.BADGES."""

    @staticmethod
    def _label(text):
        return text.replace("HARVESTED - ZERO PRODUCTION", "ZERO PRODUCTION")

    def sizeHint(self, option, index):
        from PyQt6.QtCore import QSize
        from PyQt6.QtGui import QFontMetrics
        f = QFont(option.font)
        f.setPointSizeF(8.5)
        f.setBold(True)
        return QSize(QFontMetrics(f).horizontalAdvance(self._label(str(index.data() or ""))) + 30, 30)

    def paint(self, painter, option, index):
        text = str(index.data() or "")
        fill, ink = theme.BADGES.get(text, (theme.SLATE_LIGHT, "#4b5750"))
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(option.rect, option.palette.highlight())
        elif index.row() % 2:
            painter.fillRect(option.rect, QColor("#f8fbf9"))
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = QFont(option.font)
        font.setPointSizeF(8.5)
        font.setBold(True)
        painter.setFont(font)
        label = self._label(text)
        w = painter.fontMetrics().horizontalAdvance(label) + 22
        r = option.rect
        pill = QRectF(r.x() + 6, r.y() + (r.height() - 22) / 2, min(w, r.width() - 12), 22)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(fill))
        painter.drawRoundedRect(pill, 11, 11)
        painter.setPen(QColor(ink))
        painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, label)
        painter.restore()


def make_table(headers, badge_columns=(), fit_columns=()) -> QTableWidget:
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(list(headers))
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(34)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.horizontalHeader().setHighlightSections(False)
    table.setShowGrid(False)
    table.setFrameShape(QTableWidget.Shape.NoFrame)
    for col in badge_columns:
        table.setItemDelegateForColumn(col, BadgeDelegate(table))
    # narrow columns (ids, numbers, dates, badges) shrink to their content; text columns share the rest
    for col in set(fit_columns) | set(badge_columns):
        table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
    table.setWordWrap(False)
    table.setTextElideMode(Qt.TextElideMode.ElideRight)
    return table


def set_cell(table, row, col, text, *, right=False, muted=False):
    item = QTableWidgetItem(str(text))
    item.setToolTip(str(text))
    align = Qt.AlignmentFlag.AlignVCenter | (Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft)
    item.setTextAlignment(align)
    if muted:
        item.setForeground(QColor(theme.MUTED))
    table.setItem(row, col, item)


def show_info(parent, text, title="Saved"):
    QMessageBox.information(parent, title, text)


def confirm(parent, text, title="Please confirm") -> bool:
    return QMessageBox.question(parent, title, text) == QMessageBox.StandardButton.Yes


class EntityPage(QWidget):
    """List page with search, 'show inactive', Add / Edit / Deactivate. Subclasses fill in the specifics."""

    title = ""
    subtitle = ""
    noun = "record"
    headers: tuple = ()
    right_columns: tuple = ()
    badge_columns: tuple = ()
    id_key = "id"

    def __init__(self, repo):
        super().__init__()
        self.setObjectName("page")
        self.repo = repo
        self.rows: list = []

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(12)

        title = QLabel(self.title)
        title.setObjectName("pageTitle")
        sub = QLabel(self.subtitle)
        sub.setObjectName("pageSub")
        root.addWidget(title)
        root.addWidget(sub)

        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(f"Search {self.noun}s...")
        self.search.setClearButtonEnabled(True)
        self.show_inactive = QCheckBox("Show inactive")
        self.add_btn = QPushButton(f"Add {self.noun}")
        self.add_btn.setObjectName("primary")
        self.edit_btn = QPushButton("Edit")
        self.toggle_btn = QPushButton("Deactivate")
        bar.addWidget(self.search, 1)
        bar.addWidget(self.show_inactive)
        bar.addWidget(self.add_btn)
        bar.addWidget(self.edit_btn)
        bar.addWidget(self.toggle_btn)
        root.addLayout(bar)

        self.table = make_table(self.headers, self.badge_columns, tuple(self.right_columns))
        root.addWidget(self.table, 1)
        self.empty = QLabel("")
        self.empty.setObjectName("emptyState")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.empty)
        self.count = QLabel("")
        self.count.setObjectName("pageSub")
        root.addWidget(self.count)

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(250)
        self._debounce.timeout.connect(self.refresh)
        self.search.textChanged.connect(lambda _t: self._debounce.start())
        self.show_inactive.toggled.connect(lambda _c: self.refresh())
        self.add_btn.clicked.connect(self.on_add)
        self.edit_btn.clicked.connect(self.on_edit)
        self.toggle_btn.clicked.connect(self.on_toggle)
        self.table.itemSelectionChanged.connect(self._sync_buttons)
        self.table.doubleClicked.connect(lambda _i: self.on_edit())
        self._sync_buttons()

    # ---- to be provided by each page --------------------------------------
    def fetch(self, term, include_inactive) -> list:
        raise NotImplementedError

    def row_values(self, row) -> tuple:
        raise NotImplementedError

    def edit_dialog(self, row=None) -> bool:
        """Open the add/edit dialog and save. Return True if something was saved."""
        raise NotImplementedError

    def apply_active(self, row, active: bool) -> None:
        raise NotImplementedError

    def deactivation_warning(self, row):
        return None

    # ---- behaviour -----------------------------------------------------------
    def selected(self):
        r = self.table.currentRow()
        return self.rows[r] if 0 <= r < len(self.rows) else None

    def _sync_buttons(self):
        row = self.selected()
        self.edit_btn.setEnabled(row is not None)
        self.toggle_btn.setEnabled(row is not None)
        self.toggle_btn.setText("Reactivate" if row is not None and not row["is_active"] else "Deactivate")

    def refresh(self):
        ok, rows = run_safely(self, lambda: self.fetch(self.search.text(), self.show_inactive.isChecked()),
                              "Could not load data")
        if not ok:
            return
        self.rows = rows
        self.table.setRowCount(0)
        for row in rows:
            r = self.table.rowCount()
            self.table.insertRow(r)
            muted = not row["is_active"]
            for c, value in enumerate(self.row_values(row)):
                set_cell(self.table, r, c, value, right=c in self.right_columns, muted=muted)
        searching = bool(self.search.text().strip())
        if rows:
            self.empty.setText("")
        else:
            self.empty.setText(f"No {self.noun}s match your search." if searching
                               else f"No {self.noun}s yet. Click \"Add {self.noun}\" to create the first one.")
        self.table.setVisible(bool(rows))
        self.count.setText(f"{len(rows)} {self.noun}(s) shown")
        self._sync_buttons()

    def on_add(self):
        if self.edit_dialog(None):
            self.refresh()

    def on_edit(self):
        row = self.selected()
        if row is not None and self.edit_dialog(row):
            self.refresh()

    def on_toggle(self):
        row = self.selected()
        if row is None:
            return
        if row["is_active"]:
            warning = self.deactivation_warning(row)
            if not confirm(self, warning or f"Mark this {self.noun} as inactive? Its history is kept."):
                return
            ok, _ = run_safely(self, lambda: self.apply_active(row, False))
        else:
            ok, _ = run_safely(self, lambda: self.apply_active(row, True))
        if ok:
            self.refresh()
