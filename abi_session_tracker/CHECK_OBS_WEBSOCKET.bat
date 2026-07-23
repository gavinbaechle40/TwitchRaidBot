@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run SETUP_AND_RUN.bat first.& pause & exit /b 1)
".venv\Scripts\python.exe" "check_obs_websocket.py"
if errorlevel 1 pause
