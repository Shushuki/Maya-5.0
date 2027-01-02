@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
".venv\Scripts\python.exe" -B Source\python\companion_check.py
echo.
pause
