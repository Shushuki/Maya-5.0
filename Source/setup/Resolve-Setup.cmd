@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
echo This fetches Google's face model, about 4 MB, for "zoom when he opens his mouth" in DaVinci Resolve.
..\.venv\Scripts\python.exe -c "import mediapipe" 2>nul
if errorlevel 1 (
 echo Run Webcam-Setup.cmd first.
 pause
 exit /b 1
)
..\.venv\Scripts\python.exe -B setup\resolve_setup.py
echo.
pause
