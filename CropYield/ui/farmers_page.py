from PyQt6.QtWidgets import QDialog

from ui.common import EntityPage, confirm, run_safely
from ui.dialogs import FarmerForm


class FarmersPage(EntityPage):
    title = "Farmers"
    subtitle = "People responsible for farms. Inactive farmers are hidden, never deleted."
    noun = "farmer"
    headers = ("ID", "Farmer", "Active farms", "Status")
    badge_columns = (3,)
    right_columns = (0, 2)

    def fetch(self, term, include_inactive):
        return self.repo.list_farmers(term, include_inactive)

    def row_values(self, r):
        return (r["farmer_id"], r["farmer_name"], r["active_farms"], "Active" if r["is_active"] else "Inactive")

    def edit_dialog(self, row=None):
        form = FarmerForm(self, row)
        if form.exec() != QDialog.DialogCode.Accepted:
            return False
        name = form.name()
        exclude = row["farmer_id"] if row else None
        ok, dupes = run_safely(self, lambda: self.repo.similar_farmers(name, exclude))
        if not ok:
            return False
        if dupes and not confirm(self, f"A farmer named \"{dupes[0]['farmer_name']}\" already exists. "
                                       "Two different people can share a name, but this may be a duplicate.\n\n"
                                       "Save anyway?", "Possible duplicate"):
            return False
        if row:
            ok, _ = run_safely(self, lambda: self.repo.rename_farmer(row["farmer_id"], name))
        else:
            ok, _ = run_safely(self, lambda: self.repo.create_farmer(name))
        return ok

    def apply_active(self, row, active):
        self.repo.set_farmer_active(row["farmer_id"], active)

    def deactivation_warning(self, row):
        if row["active_farms"]:
            return (f"{row['farmer_name']} is responsible for {row['active_farms']} active farm(s). "
                    "Those farms stay active. Mark this farmer inactive anyway?")
        return None
