@echo off
cd /d "%~dp0"
copy /y session.example.json session.json >nul
echo Session reset.
pause
