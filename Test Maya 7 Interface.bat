@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
echo Her real window is opened in a browser that nobody sees. Close Maya first.
echo Nothing goes online and nothing is sent. About two minutes.
echo.
".venv\Scripts\python.exe" -B "Tests\test_maya7_interface.py" %*
pause
