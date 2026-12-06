from PyQt6.QtWidgets import QDialog, QMessageBox

from ui.common import EntityPage, confirm, run_safely
from ui.dialogs import FarmForm


class FarmsPage(EntityPage):
    title = "Farms"
    subtitle = "Each farm belongs to one primary responsible farmer and contains plots."
    noun = "farm"
    headers = ("ID", "Farm", "Responsible farmer", "Active plots", "Status")
    badge_columns = (4,)
    right_columns = (0, 3)

    def fetch(self, term, include_inactive):
        return self.repo.list_farms(term, include_inactive)

    def row_values(self, r):
        return (r["farm_id"], r["farm_name"], r["farmer_name"], r["active_plots"],
                "Active" if r["is_active"] else "Inactive")

    def edit_dialog(self, row=None):
        ok, farmers = run_safely(self, lambda: self.repo.farmer_options(row["farmer_id"] if row else None))
        if not ok:
            return False
        if not farmers:
            QMessageBox.information(self, "No farmers yet", "Register a farmer first (Farmers page), then add the farm.")
            return False
        form = FarmForm(self, farmers, row)
        if form.exec() != QDialog.DialogCode.Accepted:
            return False
        farmer_id, name = form.values()
        exclude = row["farm_id"] if row else None
        ok, dupes = run_safely(self, lambda: self.repo.similar_farms(farmer_id, name, exclude))
        if not ok:
            return False
        if dupes and not confirm(self, "This farmer already has a farm with that name. Save anyway?",
                                 "Possible duplicate"):
            return False
        if row:
            ok, _ = run_safely(self, lambda: self.repo.update_farm(row["farm_id"], farmer_id, name))
        else:
            ok, _ = run_safely(self, lambda: self.repo.create_farm(farmer_id, name))
        return ok

    def apply_active(self, row, active):
        self.repo.set_farm_active(row["farm_id"], active)

    def deactivation_warning(self, row):
        if row["active_plots"]:
            return (f"{row['farm_name']} still has {row['active_plots']} active plot(s). "
                    "They stay active. Mark this farm inactive anyway?")
        return None
