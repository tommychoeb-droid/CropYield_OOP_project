# Stage 8.1 - 8.3 evidence (architecture, environment, UI foundation)

| Milestone | What was built | Evidence in the repository | Verified by |
|---|---|---|---|
| 8.1 Architecture | Layered structure ui / repositories / services / database / config | `docs/ARCHITECTURE.md`; folder layout in `README.md`; no SQL in `ui/` (can be shown with `findstr /s /i "SELECT " ui\*.py`) | Code structure; every `verify_*` script uses the same layers |
| 8.2 Environment | uv project, Python >= 3.12, PyQt6, psycopg2-binary, python-dotenv, `.env` for secrets, `.gitignore` | `pyproject.toml`, `.env.example`, `.gitignore`, `config/settings.py` | `uv run python check_db.py` (see below); T8.10-14: password absent from all log files |
| 8.3 UI foundation | Theme, sidebar, header connection chip, tables with badges, forms, safe-run wrapper | `ui/theme.py`, `ui/common.py`, `ui/widgets.py`, `ui/main_window.py` | Screenshots 2026-12-04 (Farmers, Farms, Plots, Crops, Dashboard, Reports); `tests/smoke_ui.py` |

## Still to capture (2 minutes)
1. `cd C:\Projects\CropYield; uv run python check_db.py` - paste or screenshot the output (proves 8.2 end to end).
2. `uv run python tests/smoke_ui.py` - output (proves every page builds).
Save both as `docs/evidence/screenshots/8_2_check_db.png` and `8_3_smoke_ui.png`.
