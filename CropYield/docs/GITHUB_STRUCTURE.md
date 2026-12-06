# GitHub structure and release checklist

**Repository:** `cropyield` (private until marking is finished). Default branch `main`; one branch per stage if you want history (`stage-8`, `stage-9`).

**Commit** : source (`app.py`, `config/`, `database/`, `repositories/`, `services/`, `ui/`, `tests/`), `pyproject.toml`, `uv.lock`, `.env.example`, `.gitignore`,
`README.md`, `docs/` (guides, evidence, QA register, report), `database/sql/*.sql`, `exports/.gitkeep`, `logs/.gitkeep`.

**Never commit:** `.env` (password), `.venv/`, `logs/*.log`, `exports/*` (may contain farm data), `__pycache__/`.

**Commit message style:** `8.9: add Reports screen and CSV/JSON export` / `fix: refuse tab-only names (found by verify_8_10)`.

**Release checklist (before submission)**
- [ ] `git status` shows no `.env`; `git log -p -- .env` is empty (if a password was ever committed: change it and rewrite history)
- [ ] fresh clone into an empty folder, follow `docs/INSTALL_GUIDE.md` exactly; app starts
- [ ] all `verify_*` scripts end with 0 failed; logs saved in `docs/evidence/`
- [ ] `docs/qa/QA_TEST_REGISTER.csv` complete, screenshots in `docs/evidence/screenshots/`
- [ ] README tag line, screenshots and install steps checked by someone else
- [ ] tag `v1.0` and attach the report PDF
