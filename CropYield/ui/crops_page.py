"""Crops and varieties: two linked lists (crops on the left, the selected crop's varieties on the right)."""
from __future__ import annotations

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget)

from ui.common import confirm, make_table, run_safely, set_cell
from ui.dialogs import NameForm


class CropsPage(QWidget):
    def __init__(self, repo):
        super().__init__()
        self.setObjectName("page")
        self.repo = repo
        self.crops: list = []
        self.varieties: list = []

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 20)
        root.setSpacing(10)
        title = QLabel("Crops and varieties")
        title.setObjectName("pageTitle")
        sub = QLabel("The lists used when planting. Nothing is deleted: an inactive crop or variety leaves the pick-lists, "
                     "while every planting, harvest and report that used it stays unchanged.")
        sub.setObjectName("pageSub")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search crops or varieties...")
        self.search.setClearButtonEnabled(True)
        self.show_inactive = QCheckBox("Show inactive")
        bar.addWidget(self.search, 1)
        bar.addWidget(self.show_inactive)
        root.addLayout(bar)

        body = QHBoxLayout()
        body.setSpacing(18)
        # ---- crops (left)
        left = QVBoxLayout()
        left.addWidget(self._heading("Crops"))
        self.crop_table = make_table(("Crop", "Varieties", "Status"), badge_columns=(2,), fit_columns=(1,))
        left.addWidget(self.crop_table, 1)
        lb = QHBoxLayout()
        self.add_crop = QPushButton("Add crop")
        self.add_crop.setObjectName("primary")
        self.edit_crop = QPushButton("Rename")
        self.toggle_crop = QPushButton("Deactivate")
        for b in (self.add_crop, self.edit_crop, self.toggle_crop):
            lb.addWidget(b)
        left.addLayout(lb)
        # ---- varieties (right)
        right = QVBoxLayout()
        self.var_heading = self._heading("Varieties")
        right.addWidget(self.var_heading)
        self.var_table = make_table(("Variety", "Plantings", "Status"), badge_columns=(2,), fit_columns=(1,))
        right.addWidget(self.var_table, 1)
        rb = QHBoxLayout()
        self.add_var = QPushButton("Add variety")
        self.add_var.setObjectName("primary")
        self.edit_var = QPushButton("Rename")
        self.toggle_var = QPushButton("Deactivate")
        for b in (self.add_var, self.edit_var, self.toggle_var):
            rb.addWidget(b)
        right.addLayout(rb)
        body.addLayout(left, 1)
        body.addLayout(right, 1)
        root.addLayout(body, 1)
        self.count = QLabel("")
        self.count.setObjectName("pageSub")
        root.addWidget(self.count)

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(250)
        self._debounce.timeout.connect(self.refresh)
        self.search.textChanged.connect(lambda _t: self._debounce.start())
        self.show_inactive.toggled.connect(lambda _c: self.refresh())
        self.crop_table.itemSelectionChanged.connect(self._crop_selected)
        self.var_table.itemSelectionChanged.connect(self._sync)
        self.add_crop.clicked.connect(self.on_add_crop)
        self.edit_crop.clicked.connect(self.on_rename_crop)
        self.toggle_crop.clicked.connect(self.on_toggle_crop)
        self.add_var.clicked.connect(self.on_add_variety)
        self.edit_var.clicked.connect(self.on_rename_variety)
        self.toggle_var.clicked.connect(self.on_toggle_variety)
        self.crop_table.doubleClicked.connect(lambda _i: self.on_rename_crop())
        self.var_table.doubleClicked.connect(lambda _i: self.on_rename_variety())
        self._sync()

    @staticmethod
    def _heading(text):
        label = QLabel(text)
        label.setObjectName("pageTitle")
        label.setStyleSheet("font-size: 15px;")
        return label

    # ------------------------------------------------------------------ selection helpers
    def selected_crop(self):
        r = self.crop_table.currentRow()
        return self.crops[r] if 0 <= r < len(self.crops) else None

    def selected_variety(self):
        r = self.var_table.currentRow()
        return self.varieties[r] if 0 <= r < len(self.varieties) else None

    def _sync(self):
        crop, var = self.selected_crop(), self.selected_variety()
        self.edit_crop.setEnabled(crop is not None)
        self.toggle_crop.setEnabled(crop is not None)
        self.toggle_crop.setText("Reactivate" if crop is not None and not crop["is_active"] else "Deactivate")
        self.add_var.setEnabled(crop is not None and crop["is_active"])
        self.edit_var.setEnabled(var is not None)
        self.toggle_var.setEnabled(var is not None)
        self.toggle_var.setText("Reactivate" if var is not None and not var["is_active"] else "Deactivate")

    # ------------------------------------------------------------------ loading
    def refresh(self, select_id=None):
        keep = select_id if select_id is not None else (self.selected_crop()["crop_id"] if self.selected_crop() else None)
        ok, crops = run_safely(self, lambda: self.repo.list_crops(self.search.text(), self.show_inactive.isChecked()),
                               "Could not load crops")
        if not ok:
            return
        self.crops = crops
        t = self.crop_table
        t.blockSignals(True)
        t.setRowCount(0)
        for row in crops:
            r = t.rowCount()
            t.insertRow(r)
            muted = not row["is_active"]
            vtxt = f"{row['active_varieties']}" if row["active_varieties"] == row["varieties"] else f"{row['active_varieties']} of {row['varieties']}"
            for c, v in enumerate((row["crop_name"], vtxt, "Active" if row["is_active"] else "Inactive")):
                set_cell(t, r, c, v, right=c == 1, muted=muted)
        t.blockSignals(False)
        if crops:
            idx = next((i for i, c in enumerate(crops) if c["crop_id"] == keep), 0)
            t.selectRow(idx)
        self._crop_selected()
        self.count.setText(f"{len(crops)} crop(s) shown")

    def _crop_selected(self):
        crop = self.selected_crop()
        t = self.var_table
        t.setRowCount(0)
        self.varieties = []
        if crop is None:
            self.var_heading.setText("Varieties")
            self._sync()
            return
        self.var_heading.setText(f"Varieties of {crop['crop_name']}")
        ok, rows = run_safely(self, lambda: self.repo.list_varieties(crop["crop_id"], self.show_inactive.isChecked()),
                              "Could not load varieties")
        if ok:
            self.varieties = rows
            for row in rows:
                r = t.rowCount()
                t.insertRow(r)
                for c, v in enumerate((row["variety_name"], row["plantings"], "Active" if row["is_active"] else "Inactive")):
                    set_cell(t, r, c, v, right=c == 1, muted=not row["is_active"])
        self._sync()

    # ------------------------------------------------------------------ actions
    def _name_dialog(self, title, label, current="", hint=""):
        form = NameForm(self, title, label, current, hint)
        return form.name() if form.exec() == QDialog.DialogCode.Accepted else None

    def on_add_crop(self):
        name = self._name_dialog("Add crop", "Crop name", hint="For example Rice. Add its varieties afterwards.")
        if name is not None:
            ok, new_id = run_safely(self, lambda: self.repo.create_crop(name))
            if ok:
                self.search.blockSignals(True)
                self.search.clear()
                self.search.blockSignals(False)
                self.refresh(select_id=new_id)

    def on_rename_crop(self):
        crop = self.selected_crop()
        if crop is None:
            return
        name = self._name_dialog("Rename crop", "Crop name", crop["crop_name"])
        if name is not None:
            ok, _ = run_safely(self, lambda: self.repo.rename_crop(crop["crop_id"], name))
            if ok:
                self.refresh()

    def on_toggle_crop(self):
        crop = self.selected_crop()
        if crop is None:
            return
        if crop["is_active"]:
            note = (f" Its {crop['active_varieties']} active variet{'y' if crop['active_varieties'] == 1 else 'ies'} "
                    "stay active but can no longer be picked while the crop is inactive." if crop["active_varieties"] else "")
            if not confirm(self, f"Mark \"{crop['crop_name']}\" as inactive? It leaves the pick-lists; existing plantings, "
                                 f"harvests and reports are kept.{note}"):
                return
        ok, _ = run_safely(self, lambda: self.repo.set_crop_active(crop["crop_id"], not crop["is_active"]))
        if ok:
            self.refresh()

    def on_add_variety(self):
        crop = self.selected_crop()
        if crop is None:
            return
        name = self._name_dialog(f"Add variety of {crop['crop_name']}", "Variety name")
        if name is not None:
            ok, _ = run_safely(self, lambda: self.repo.create_variety(crop["crop_id"], name))
            if ok:
                self.refresh()

    def on_rename_variety(self):
        var = self.selected_variety()
        if var is None:
            return
        name = self._name_dialog("Rename variety", "Variety name", var["variety_name"])
        if name is not None:
            ok, _ = run_safely(self, lambda: self.repo.rename_variety(var["variety_id"], name))
            if ok:
                self.refresh()

    def on_toggle_variety(self):
        var = self.selected_variety()
        if var is None:
            return
        if var["is_active"] and not confirm(self, f"Mark \"{var['variety_name']}\" as inactive? It leaves the pick-lists; "
                                                  "its existing plantings and harvests are kept."):
            return
        ok, _ = run_safely(self, lambda: self.repo.set_variety_active(var["variety_id"], not var["is_active"]))
        if ok:
            self.refresh()
