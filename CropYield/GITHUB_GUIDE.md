# GitHub guide - pushing CropYield into the shared repository (collaborator workflow)

Situation: your partner owns the repository (`CropYield_OOP_project`: `CropYield (2).py`, `README.md`, `LICENSE`). You are a collaborator. Goal: add the database project and the integrated app **without touching his original files**.

## A. One-time setup
1. Accept the invitation (github.com > bell icon / your email). Until you accept, every push fails with 403.
2. Install Git for Windows (`git --version` must work). Then, once:
   ```
   git config --global user.name "Your Name"
   git config --global user.email "the-email-on-your-github-account"
   ```
3. Back up first: copy `C:\Projects\CropYield` to `C:\Projects\_backup_CropYield` (a plain folder copy).

## B. Clone his repository (a fresh folder, not inside CropYield)
```
cd C:\Projects
git clone https://github.com/HIS-USERNAME/CropYield_OOP_project.git shared-repo
cd shared-repo
git checkout -b database-project-and-integration
```
A browser window asks you to sign in with **your** account.

## C. Decide the final layout
```
shared-repo/
  CropYield (2).py              his original - do not edit
  README.md  LICENSE            his - do not edit
  .gitignore                    NEW (protects .env)         <- from FOR_SHARED_REPO_ROOT
  CropYield_integrated.py       NEW                         <- from FOR_SHARED_REPO_ROOT
  verify_integration.py         NEW                         <- from FOR_SHARED_REPO_ROOT
  INTEGRATION.md                NEW                         <- from FOR_SHARED_REPO_ROOT
  DatabaseSystems_CropYield/    NEW: the whole database project (your C:\Projects\CropYield)
```

## D. Copy the files in
1. Extract the zip. Copy the four files from `FOR_SHARED_REPO_ROOT` into `C:\Projects\shared-repo\` (if `.gitignore` already exists there, open both and merge, never replace).
2. Make sure `database\sql\01_schema.sql` and `02_reference_data.sql` exist in your project (see the install guide), then copy the project **without secrets**:
   ```
   robocopy C:\Projects\CropYield C:\Projects\shared-repo\DatabaseSystems_CropYield /E /XD .venv .git __pycache__ .pytest_cache logs exports /XF .env *.pyc *.log
   ```
   (robocopy exit codes 0-7 mean success.)
3. Copy the `docs\GITHUB_GUIDE.md` from this zip into `DatabaseSystems_CropYield\docs\`.

## E. Safety checks (do not skip)
```
cd C:\Projects\shared-repo
dir .env
dir DatabaseSystems_CropYield\.env
```
Both must say "not found". Then:
```
git status
```
Everything listed must be new files from the layout in section C. **If you see `.env`, `.venv`, `logs` or `exports`, stop.** Do not run `git add .` until the list is clean. Also confirm `CropYield (2).py`, `README.md` and `LICENSE` are **not** listed as modified.

## F. Commit and push the branch
```
git add .
git status
git commit -m "Add Database Systems project and integrated OOP app (shared CropYield database)"
git pull origin main --no-rebase
git push -u origin database-project-and-integration
```
If `git pull` reports a conflict, stop and send the message to your assistant instead of choosing.

## G. Pull request (the yellow "Compare & pull request" button)
That button appears after a branch is pushed. Click it, then:
1. Title: `Add database project and integrated app`. Description: what you added (the layout above) and that the original file is unchanged.
2. Click the **Files changed** tab and read the list. It must contain only new files. If `.env` is there, close the pull request and fix it (section I).
3. Click **Create pull request**. Tell your partner to open it, read it, and approve.
4. Merge it: **Merge pull request** > **Confirm merge** (either of you; agree who). Then **Delete branch**.
   - If you are told "Branch is out-of-date" or "has conflicts": click **Update branch**, or ask for help.

## H. After the merge
```
git checkout main
git pull origin main
```
Check on github.com: the new folder and files are on `main`, `.env` is nowhere. Optional tag (a name that cannot clash with his): `git tag dbms-final-v1` then `git push origin dbms-final-v1`.

## I. If something went wrong
| Problem | What to do |
|---|---|
| `403 Permission denied` | Invitation not accepted, or you signed in with the wrong account (Windows Credential Manager > remove `git:https://github.com`, push again) |
| `rejected ... non-fast-forward` | Someone pushed first: `git pull origin main --no-rebase`, then push again. Never `--force` |
| `refusing to merge unrelated histories` | You used `git init` instead of cloning. Re-do section B |
| `.env` appears in `git status` | `git restore --staged .env`; check `.gitignore` contains `.env`. Never commit it |
| `.env` already committed or pushed | Do not just delete it. Change the PostgreSQL password (`ALTER ROLE cropyield_app WITH PASSWORD '...'`), update your local `.env`, and ask for help to remove it from history |
| Pull request shows hundreds of files | You copied `.venv` or `logs`; close it, redo section D without them |

## J. Working together afterwards
Before you start: `git checkout main; git pull`. Make a branch per task (`git checkout -b fix-report-layout`), commit small, push the branch, open a pull request. Never edit `main` directly while the other person is also working.
