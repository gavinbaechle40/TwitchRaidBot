@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Run setup.bat first.
  pause
  exit /b 1
)

set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "TARGET=%STARTUP%\ABI Session Tracker.vbs"

(
  echo Set shell = CreateObject^("WScript.Shell"^)
  echo shell.Run "cmd /c cd /d ""%~dp0"" ^&^& run_tracker.bat", 0, False
) > "%TARGET%"

echo.
echo ABI Session Tracker will now start automatically when you sign into Windows.
echo OBS may start before or after the tracker. The tracker will keep retrying.
echo.
pause
