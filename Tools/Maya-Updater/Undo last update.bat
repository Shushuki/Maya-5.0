@echo off
title Undo last update
"%~dp0..\..\Maya-5.0\.venv\Scripts\python.exe" -B "%~dp0update.py" --undo
echo.
pause
