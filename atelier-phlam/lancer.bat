@echo off
REM Lancement Windows : double-cliquez. Première fois : installe les dépendances.
cd /d "%~dp0"
if not exist .venv (
  py -3 -m venv .venv || python -m venv .venv
  .venv\Scripts\pip install -r requirements.txt
)
start "" http://127.0.0.1:5000
.venv\Scripts\python run.py %*
pause
