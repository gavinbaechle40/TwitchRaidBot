@echo off
setlocal
set "TARGET=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\ABI Session Tracker.vbs"

if exist "%TARGET%" (
  del /Q "%TARGET%"
  echo ABI Session Tracker was removed from Windows startup.
) else (
  echo ABI Session Tracker was not installed in Windows startup.
)
echo.
pause
