@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
echo Close Maya first. Fetching sherpa-onnx, the engine for live hearing.
..\.venv\Scripts\python.exe -m pip install --upgrade --disable-pip-version-check "sherpa-onnx>=1.12.40,<3"
if errorlevel 1 (
 echo The download failed. Nothing was changed. Check the internet and try again.
 pause
 exit /b 1
)
..\.venv\Scripts\python.exe -B python\live.py
pause
