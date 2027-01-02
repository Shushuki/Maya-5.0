@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
".venv\Scripts\python.exe" -B "Source\python\maya6_test.py" talk
pause
