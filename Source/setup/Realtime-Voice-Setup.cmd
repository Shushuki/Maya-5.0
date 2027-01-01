@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd first.
 pause
 exit /b 1
)
echo Close Maya and games first. This fetches a fast local voice, about 2 GB, and tests it on this PC.
echo Everything goes into a folder of its own, so nothing that works now can break.
pause
..\.venv\Scripts\python.exe -B setup\realtime_setup.py
pause
