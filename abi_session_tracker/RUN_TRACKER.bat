@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo First-time setup has not been completed.
    echo Launching SETUP_AND_RUN.bat...
    call "%~dp0SETUP_AND_RUN.bat"
    exit /b %errorlevel%
)

".venv\Scripts\python.exe" "app.py"
if errorlevel 1 pause
endlocal
