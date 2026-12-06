@echo off
REM Free Background Remover — one-command run (Windows)
if not exist .venv (
  python -m venv .venv
  .venv\Scripts\pip install -q -r requirements.txt
)
.venv\Scripts\python -m bg_remover.main
