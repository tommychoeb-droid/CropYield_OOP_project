from PyQt6.QtWidgets import QDialog, QMessageBox

from ui.common import EntityPage, confirm, run_safely
from ui.dialogs import PlotForm


class PlotsPage(EntityPage):
    title = "Plots"
    subtitle = "Land parcels inside farms. Area is optional: blank means unknown, not zero."
    noun = "plot"
    headers = ("ID", "Plot", "Farm", "Farmer", "District", "Locality", "Area (ha)", "Soil", "Cycles", "Status")
    badge_columns = (9,)
    right_columns = (0, 6, 8)

    def fetch(self, term, include_inactive):
        return self.repo.list_plots(term, include_inactive)

    def row_values(self, r):
        area = "Unknown" if r["plot_area_ha"] is None else f"{float(r['plot_area_ha']):,.3f}"
        return (r["plot_id"], r["plot_name"], r["farm_name"], r["farmer_name"], r["district_name"],
                r["locality"] or "-", area, r["primary_soil_type"] or "-", r["cycles"],
                "Active" if r["is_active"] else "Inactive")

    def edit_dialog(self, row=None):
        ok, data = run_safely(self, lambda: (self.repo.farm_options(row["farm_id"] if row else None),
                                             self.repo.district_options(), self.repo.soil_options()))
        if not ok:
            return False
        farms, districts, soils = data
        if not farms:
            QMessageBox.information(self, "No farms yet", "Register a farm first (Farms page), then add the plot.")
            return False
        form = PlotForm(self, farms, districts, soils, row)
        if form.exec() != QDialog.DialogCode.Accepted:
            return False
        farm_id, district_id, name, locality, area, soil = form.values()
        exclude = row["plot_id"] if row else None
        ok, dupes = run_safely(self, lambda: self.repo.similar_plots(farm_id, name, exclude))
        if not ok:
            return False
        if dupes and not confirm(self, "This farm already has a plot with that name. Save anyway?",
                                 "Possible duplicate"):
            return False
        if row:   # the database trigger blocks an area smaller than existing plantings
            ok, _ = run_safely(self, lambda: self.repo.update_plot(row["plot_id"], farm_id, district_id, name,
                                                                   locality, area, soil))
        else:
            ok, _ = run_safely(self, lambda: self.repo.create_plot(farm_id, district_id, name, locality, area, soil))
        return ok

    def apply_active(self, row, active):
        self.repo.set_plot_active(row["plot_id"], active)

    def deactivation_warning(self, row):
        if row["cycles"]:
            return (f"This plot has {row['cycles']} production cycle(s). Its history is kept. "
                    "Mark the plot inactive?")
        return None
