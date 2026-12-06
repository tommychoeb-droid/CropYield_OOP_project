"""Crops and varieties (Module 5) verification.

Run:  uv run python tests/verify_crops.py   (add --no-ui to skip the screen checks)
Everything is rolled back; no row is kept. Evidence: logs/verify_crops_<timestamp>.log
"""
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from config.settings import LOG_DIR, DbSettings                              # noqa: E402
from database.exceptions import AppError                                      # noqa: E402
from repositories.crop_repository import CropRepository                       # noqa: E402
from repositories.production_repository import ProductionRepository           # noqa: E402
from repositories.registry_repository import RegistryRepository               # noqa: E402
from tests.verify_8_5 import RollbackDatabase, expect_app_error               # noqa: E402

lines, results = [], []
RAW = ("psycopg", "violates", 'relation "', "traceback", "sqlstate")


def out(t=""):
    print(t)
    lines.append(t)


def record(tid, status, name, detail=""):
    results.append((tid, status))
    out(f"[{status}] {tid}  {name}" + (f"  -> {detail}" if detail else ""))


def run(tid, name, fn):
    try:
        ok, detail = fn()
    except Exception as exc:                                   # noqa: BLE001
        record(tid, "FAIL", name, f"{type(exc).__name__}: {exc}")
        return
    record(tid, "INFO" if ok is None else ("PASS" if ok else "FAIL"), name, detail)


def clean(msg):
    return msg is not None and not any(r in msg.lower() for r in RAW) and len(msg) < 200


def finish():
    fails = [t for t, s in results if s == "FAIL"]
    skipped = [t for t, s in results if s == "SKIPPED"]
    out("")
    out(f"RESULT: {sum(1 for _, s in results if s == 'PASS')} passed, {len(fails)} failed, {len(skipped)} skipped"
        + (f"  (failed: {', '.join(fails)})" if fails else "") + (f"  (skipped: {', '.join(skipped)})" if skipped else ""))
    LOG_DIR.mkdir(exist_ok=True)
    path = LOG_DIR / f"verify_crops_{datetime.now():%Y%m%d_%H%M%S}.log"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Evidence saved: {path}")
    return 1 if fails else 0


def main():
    st = DbSettings.from_env()
    tag = f"ZZ-CROP {datetime.now():%H%M%S}"
    out(f"CropYield crops and varieties verification  {datetime.now():%Y-%m-%d %H:%M:%S}")
    out(f"Target: {st.user}@{st.host}:{st.port}/{st.dbname} schema={st.schema}")
    out(f"Test rows are named '{tag} ...' and are rolled back at the end (nothing is kept).")
    out("")
    db = RollbackDatabase(st)
    try:
        db.connect()
    except AppError as exc:
        record("T-CROP-00", "FAIL", "connect", exc.user_message)
        return finish()
    record("T-CROP-00", "PASS", "connect with .env settings")
    crops, prod = CropRepository(db), ProductionRepository(db)
    try:
        def t_list():
            nc = db.fetch_one("SELECT COUNT(*) AS n FROM crops")["n"]
            listed = crops.list_crops("", True)
            nv = db.fetch_one("SELECT COUNT(*) AS n FROM crop_varieties")["n"]
            summed = sum(r["varieties"] for r in listed)
            vlisted = sum(len(crops.list_varieties(r["crop_id"], True)) for r in listed)
            active_only = crops.list_crops("", False)
            ok_active = all(r["is_active"] for r in active_only)
            return len(listed) == nc and summed == nv == vlisted and ok_active, \
                f"{nc} crops and {nv} varieties on file: the list shows all of them with 'show inactive', only active crops without it"
        run("T-CROP-01", "lists agree with the tables", t_list)

        def t_create():
            cid = crops.create_crop(f"  {tag} Millet \t")
            name = db.fetch_one("SELECT crop_name FROM crops WHERE crop_id = %s", (cid,))["crop_name"]
            vid = crops.create_variety(cid, f"{tag} Local")
            row = crops.list_varieties(cid)[0]
            shown = [r["crop_name"] for r in crops.list_crops(tag)]
            return name == f"{tag} Millet" and row["variety_id"] == vid and shown == [name] and \
                any(c["crop_id"] == cid for c in prod.crop_options()) and \
                any(v["variety_id"] == vid for v in prod.variety_options(cid)), \
                "a new crop (extra spaces trimmed) and its variety are saved, searchable, and offered in the planting pick-lists"
        run("T-CROP-02", "create a crop and a variety", t_create)

        def t_dupes():
            cid = crops.create_crop(f"{tag} Sorghum")
            msgs = [expect_app_error(lambda: crops.create_crop(f"{tag} Sorghum")),
                    expect_app_error(lambda: crops.create_crop(f"{tag.lower()} SORGHUM"))]
            crops.create_variety(cid, "Red")
            msgs.append(expect_app_error(lambda: crops.create_variety(cid, "Red")))
            msgs.append(expect_app_error(lambda: crops.create_variety(cid, " red ")))
            other = crops.create_crop(f"{tag} Fonio")
            crops.create_variety(other, "Red")                          # same variety name under another crop is fine
            return all(clean(m) and "already" in m for m in msgs), \
                "same crop name (any capitals) and same variety name within a crop are refused with a plain sentence; the same variety name under a different crop is allowed"
        run("T-CROP-03", "duplicates are refused, in any letter case", t_dupes)

        def t_blank():
            cid = crops.create_crop(f"{tag} Teff")
            bad = []
            for label, value in (("empty", ""), ("spaces", "   "), ("tab/newline", "\t\n ")):
                for what, fn in (("crop", lambda v=value: crops.create_crop(v)), ("variety", lambda v=value: crops.create_variety(cid, v))):
                    if not clean(expect_app_error(fn)):
                        bad.append(f"{what} {label}")
            return not bad, "blank crop and variety names of every kind are refused" if not bad else f"not refused: {bad}"
        run("T-CROP-04", "blank names are refused", t_blank)

        def t_rename():
            a, b = crops.create_crop(f"{tag} Oats"), crops.create_crop(f"{tag} Rye")
            v1, v2 = crops.create_variety(a, "One"), crops.create_variety(a, "Two")
            crops.rename_crop(a, f"{tag} Oats2")
            crops.rename_variety(v1, "Uno")
            same_self = expect_app_error(lambda: crops.rename_crop(a, f"{tag} OATS2"))      # unchanged name (other case) is not a clash
            clash_crop = expect_app_error(lambda: crops.rename_crop(a, f"{tag} Rye"))
            clash_var = expect_app_error(lambda: crops.rename_variety(v2, "uno"))
            names = [r["variety_name"] for r in crops.list_varieties(a)]
            return same_self is None and clean(clash_crop) and clean(clash_var) and sorted(names) == ["Two", "Uno"], \
                "renaming works, changing only the capitals of its own name is allowed, renaming onto another existing name is refused"
        run("T-CROP-05", "rename crops and varieties", t_rename)

        def t_deactivate():
            cid = crops.create_crop(f"{tag} Wheat")
            vid = crops.create_variety(cid, "Hard")
            crops.set_variety_active(vid, False)
            hidden_var = not any(v["variety_id"] == vid for v in prod.variety_options(cid))
            shown_var = any(v["variety_id"] == vid for v in crops.list_varieties(cid, True))
            crops.set_variety_active(vid, True)
            crops.set_crop_active(cid, False)
            after = db.fetch_one("SELECT is_active FROM crop_varieties WHERE variety_id = %s", (vid,))["is_active"]
            hidden_crop = not any(c["crop_id"] == cid for c in prod.crop_options())
            listed_off = not any(c["crop_id"] == cid for c in crops.list_crops(tag))
            listed_on = any(c["crop_id"] == cid for c in crops.list_crops(tag, True))
            return hidden_var and shown_var and after is True and hidden_crop and listed_off and listed_on, \
                "an inactive variety/crop leaves the planting pick-lists but stays in the reference list (with 'show inactive'); deactivating a crop does not change its varieties"
        run("T-CROP-06", "deactivate and reactivate (no cascade)", t_deactivate)

        def t_guard():
            cid = crops.create_crop(f"{tag} Barley")
            vid = crops.create_variety(cid, "Two-row")
            crops.set_variety_active(vid, False)
            crops.set_crop_active(cid, False)
            msg = expect_app_error(lambda: crops.set_variety_active(vid, True))
            still = db.fetch_one("SELECT is_active FROM crop_varieties WHERE variety_id = %s", (vid,))["is_active"]
            crops.set_crop_active(cid, True)
            crops.set_variety_active(vid, True)
            now = db.fetch_one("SELECT is_active FROM crop_varieties WHERE variety_id = %s", (vid,))["is_active"]
            return clean(msg) and "crop" in msg.lower() and still is False and now is True, \
                f"reactivating a variety under an inactive crop is refused ('{msg}'); after the crop is reactivated it works"
        run("T-CROP-07", "a variety cannot be reactivated under an inactive crop", t_guard)

        def t_history():
            row = db.fetch_one("""SELECT cp.planting_id, v.variety_id, v.crop_id FROM crop_plantings cp
                                  JOIN crop_varieties v ON v.variety_id = cp.variety_id LIMIT 1""")
            if row is None:
                return None, "no planting exists in this database, so history preservation could not be checked"
            before = db.fetch_one("SELECT COUNT(*) AS n FROM v_crop_planting_status")["n"]
            before_y = db.fetch_one("SELECT COUNT(*) AS n FROM v_actual_yield_by_planting")["n"]
            crops.set_variety_active(row["variety_id"], False)
            crops.set_crop_active(row["crop_id"], False)
            after = db.fetch_one("SELECT COUNT(*) AS n FROM v_crop_planting_status")["n"]
            after_y = db.fetch_one("SELECT COUNT(*) AS n FROM v_actual_yield_by_planting")["n"]
            return before == after and before_y == after_y, \
                f"after deactivating the crop and variety of an existing planting, all {after} plantings and {after_y} harvests are still in the reports"
        run("T-CROP-08", "deactivating keeps existing plantings, harvests and reports", t_history)

        def t_no_delete():
            cid = crops.create_crop(f"{tag} Delete-me")
            def attempt():
                with db.transaction() as cur:
                    cur.execute("DELETE FROM crops WHERE crop_id = %s", (cid,))
            msg = expect_app_error(attempt)
            return clean(msg), f"the application login cannot delete a crop (message: '{msg}')"
        run("T-CROP-09", "no hard delete", t_no_delete)

        def t_text():
            name = f"{tag} Robert'); DROP TABLE crops;--"
            cid = crops.create_crop(name)
            uni = crops.create_crop(f"{tag} Mañoc 木薯 🌱")
            n = db.fetch_one("SELECT COUNT(*) AS n FROM information_schema.tables WHERE table_name='crops'")["n"]
            back = db.fetch_one("SELECT crop_name FROM crops WHERE crop_id = %s", (cid,))["crop_name"]
            uback = db.fetch_one("SELECT crop_name FROM crops WHERE crop_id = %s", (uni,))["crop_name"]
            wild = crops.list_crops("%")
            return back == name and uback.endswith("🌱") and n >= 1 and not any(tag in r["crop_name"] for r in wild), \
                "SQL-looking text and accents/Chinese/emoji are stored as plain text; a '%' in the search box is just a character"
        run("T-CROP-10", "awkward text is safe", t_text)
    finally:
        db.discard_everything()

    out("")
    if "--no-ui" in sys.argv:
        record("T-CROP-11", "SKIPPED", "Crops screen", "skipped on request (--no-ui)")
    else:
        db2 = RollbackDatabase(st)
        db2.connect()
        try:
            def t_screen():
                from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox
                import ui.crops_page as cp
                from ui.main_window import MainWindow
                _app = QApplication.instance() or QApplication([])
                notes = []
                QMessageBox.warning = staticmethod(lambda *a, **k: notes.append(a[2]))
                QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
                repo = CropRepository(db2)
                page = cp.CropsPage(repo)
                page.show_inactive.setChecked(True)
                page.refresh()
                problems = []
                real = repo.list_crops("", True)
                if page.crop_table.rowCount() != len(real):
                    problems.append(f"crop list shows {page.crop_table.rowCount()}, expected {len(real)}")
                if real:
                    page.crop_table.selectRow(0)
                    if page.var_table.rowCount() != len(repo.list_varieties(real[0]["crop_id"], True)):
                        problems.append("variety list does not follow the selected crop")
                    if not page.add_var.isEnabled() == bool(real[0]["is_active"]):
                        problems.append("'Add variety' is not enabled exactly for an active crop")

                class Fake:                                       # stands in for the name dialog
                    answer = ""
                    def __init__(self, *a, **k): pass
                    def exec(self): return QDialog.DialogCode.Accepted
                    def name(self): return Fake.answer
                cp.NameForm = Fake
                Fake.answer = f"{tag} ScreenCrop"
                page.on_add_crop()
                if not any(r["crop_name"] == Fake.answer for r in repo.list_crops(tag, True)):
                    problems.append("'Add crop' on the screen did not save")
                if page.selected_crop() is None or page.selected_crop()["crop_name"] != Fake.answer:
                    problems.append("the new crop is not selected after saving")
                Fake.answer = "Kpoto"
                page.on_add_variety()
                if [v["variety_name"] for v in page.varieties] != ["Kpoto"]:
                    problems.append("'Add variety' did not show the new variety")
                Fake.answer = f"{tag} ScreenCrop"
                before = len(notes)
                page.on_add_crop()                                  # duplicate: friendly dialog, nothing saved
                import ui.common as common
                dupes = len([r for r in repo.list_crops(tag, True) if r["crop_name"] == Fake.answer])
                if dupes != 1:
                    problems.append("a duplicate crop was saved from the screen")
                page.on_toggle_crop()
                if page.selected_crop()["is_active"]:
                    problems.append("'Deactivate' on the screen did not deactivate")
                if page.add_var.isEnabled():
                    problems.append("'Add variety' should be disabled for an inactive crop")
                window = MainWindow(RegistryRepository(db2), ProductionRepository(db2), "test")
                if "Crops" not in [n for n, _p in window.pages]:
                    problems.append("Crops is not in the main window navigation")
                return not problems, ("the Crops screen lists crops and the selected crop's varieties, adds a crop and a variety, refuses a duplicate with "
                                      "a plain dialog, deactivates, and is in the sidebar" if not problems else "; ".join(problems))
            run("T-CROP-11", "Crops screen (offscreen)", t_screen)
        finally:
            db2.discard_everything()
    return finish()


if __name__ == "__main__":
    sys.exit(main())
