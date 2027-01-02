@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
echo Her answers in chat are tested: the right person, the right thing, no repeats. Her brain is a stand-in.
echo Nothing goes online and nothing is sent. A few seconds.
echo.
".venv\Scripts\python.exe" -B "Tests\test_thread_care.py" %*
pause
