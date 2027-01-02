@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
echo The Live Control Center is tested with a small program of its own, in a folder of its own.
echo Nothing goes online, nothing makes a sound, and Maya is not touched. About one minute.
echo For the long one, thirty minutes:  "Test Live Control Center.bat" long
echo.
".venv\Scripts\python.exe" -B "Tests\test_live_control.py" %*
pause
