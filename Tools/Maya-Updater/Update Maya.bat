@echo off
title Update Maya
"%~dp0..\..\Maya-5.0\.venv\Scripts\python.exe" -B "%~dp0update.py"
echo.
pause
