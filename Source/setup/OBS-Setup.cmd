@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
echo Close Maya first and open OBS.
..\.venv\Scripts\python.exe -m pip install --upgrade --disable-pip-version-check "obsws-python>=1.7,<2"
if errorlevel 1 (
 echo The download failed. Check the internet and run this again.
 pause
 exit /b 1
)
echo.
..\.venv\Scripts\python.exe -B setup\obs_setup.py
echo.
echo Start Maya when this says Connected. Then try: switch OBS to, and the name of a scene.
pause
