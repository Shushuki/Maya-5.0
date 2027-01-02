@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
echo The playground, the Request Center and Discord are tested. Her brain, Wikipedia and Discord are stand-ins.
echo Nothing goes online and nothing is sent. About one minute.
echo.
".venv\Scripts\python.exe" -B "Tests\test_playground.py" %*
pause
