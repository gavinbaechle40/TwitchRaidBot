@echo off
setlocal
cd /d "%~dp0"

set "PS_ARGS="
if /I "%~1"=="--recalibrate" set "PS_ARGS=-ForceCalibration"
if /I "%~1"=="--skip-calibration" set "PS_ARGS=-SkipCalibration"
if /I "%~1"=="--reconfigure-obs" del /q "%~dp0.obs_websocket_complete" 2>nul

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_calibrate_and_run.ps1" %PS_ARGS%

if errorlevel 1 (
    echo.
    echo Setup or tracker startup failed.
    echo Review the error shown above.
    pause
)
endlocal
