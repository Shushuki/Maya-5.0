@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
echo Fetching edge-tts, the package that talks to Ryan.
..\.venv\Scripts\python.exe -m pip install --upgrade --disable-pip-version-check "edge-tts>=7.2,<8"
if errorlevel 1 (
 echo The download failed. Nothing was changed. Check the internet and try again.
 pause
 exit /b 1
)
..\.venv\Scripts\python.exe -B python\ms_tts.py
pause
