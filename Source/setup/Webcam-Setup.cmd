@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
echo Close Maya first. This fetches the hand tracker, about 80 MB.
..\.venv\Scripts\python.exe -m pip install --disable-pip-version-check "matplotlib>=3.8,<3.11" "numpy>=1.26,<2" absl-py flatbuffers
if errorlevel 1 goto failed
rem Without its own list of packages: that would replace the OpenCV that Jarvis already uses.
..\.venv\Scripts\python.exe -m pip install --disable-pip-version-check --no-deps "mediapipe>=0.10.32,<0.11"
if errorlevel 1 goto failed
..\.venv\Scripts\python.exe -B setup\webcam_setup.py
if errorlevel 1 goto failed
echo.
echo Done. Start Maya and say: open the webcam.
pause
exit /b 0
:failed
echo.
echo That did not work completely. Check the internet and run this again.
pause
exit /b 1
