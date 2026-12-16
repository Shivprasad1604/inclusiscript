@echo off
REM InclusiScript - one-click start (Windows)
cd /d "%~dp0"
if not exist .venv (
  echo Creating virtual environment...
  python -m venv .venv
  .venv\Scripts\python -m pip install -r requirements.txt
)
echo.
echo  InclusiScript running at  http://localhost:8000
echo  Demo:                      http://localhost:8000/?demo=01_first_draft
echo  (Optional) set ANTHROPIC_API_KEY=your_key  before running to enable the AI layer.
echo.
start "" http://localhost:8000
.venv\Scripts\python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
