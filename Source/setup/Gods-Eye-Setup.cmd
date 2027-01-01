@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
echo Close Maya first. This fetches God's Eye View by Bilawal Sidhu (MIT licence) and needs about 1.5 GB.
echo It shows public data from the internet, so it needs a connection when you use it.
pause
..\.venv\Scripts\python.exe -B setup\godseye_setup.py
if errorlevel 2 goto node
pause
exit /b
:node
echo.
choice /c YN /m "Install the current Node.js with winget now"
if errorlevel 2 goto end
winget install --id OpenJS.NodeJS.LTS -e
echo.
echo Close this window and run Gods-Eye-Setup.cmd again, so Windows finds the new Node.js.
:end
pause
