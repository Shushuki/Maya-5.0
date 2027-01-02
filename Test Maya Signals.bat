@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
echo The connection for other parts (avatar, performance) is tested, with stand-ins.
echo Nothing goes online and nothing is sent. A few seconds.
echo.
".venv\Scripts\python.exe" -B "Tests\test_signals.py" %*
pause
