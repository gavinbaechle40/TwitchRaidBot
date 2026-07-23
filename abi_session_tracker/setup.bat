@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found.
  echo Install Python 3.11 or newer and select "Add Python to PATH".
  pause
  exit /b 1
)

python -m venv .venv
if errorlevel 1 (
  echo Failed to create virtual environment.
  pause
  exit /b 1
)

call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt

if not exist config.json copy config.example.json config.json
if not exist session.json copy session.example.json session.json
if not exist templates mkdir templates
if not exist debug mkdir debug

echo.
echo Setup complete.
echo Next: run calibrate.bat
pause
