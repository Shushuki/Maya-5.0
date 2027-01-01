@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
echo This connects Maya with your own Telegram bot. Close Maya first.
..\.venv\Scripts\python.exe -m pip install --disable-pip-version-check "python-telegram-bot>=22.2,<23"
if errorlevel 1 goto failed
..\.venv\Scripts\python.exe -B setup\telegram_setup.py
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo.
echo That did not work completely. Read the lines above and run this again.
pause
exit /b 1
