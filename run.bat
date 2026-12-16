@echo off
REM InclusiScript - one-click start (Windows)
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.11 or newer from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH" during setup, then run this file again.
  pause
  exit /b 1
)

if not exist .venv\Scripts\python.exe (
  echo Creating virtual environment...
  python -m venv .venv || goto :fail
)

REM Install or repair dependencies until one install has fully succeeded.
if not exist .venv\.installed (
  echo Installing dependencies - the first run takes a few minutes...
  .venv\Scripts\python -m pip install --upgrade pip >nul
  .venv\Scripts\python -m pip install -r requirements.txt || goto :fail
  echo ok> .venv\.installed
)

echo.
echo  InclusiScript running at  http://localhost:8000
echo  Demo:                      http://localhost:8000/?demo=01_first_draft
echo  (Optional) set ANTHROPIC_API_KEY=your_key  before running to enable the AI layer.
echo  Press Ctrl+C to stop.
echo.
start "" cmd /c "timeout /t 3 >nul & start http://localhost:8000"
.venv\Scripts\python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
exit /b 0

:fail
echo.
echo Setup failed. Check your internet connection and run this file again.
pause
exit /b 1
