@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Run setup.bat first.
  pause
  exit /b 1
)
if not exist config.json (
  echo config.json is missing. Run calibrate.bat.
  pause
  exit /b 1
)
.venv\Scripts\python.exe app.py
pause
