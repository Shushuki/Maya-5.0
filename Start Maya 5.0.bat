@echo off
setlocal
title Maya 5.0
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Her Python environment is missing. Run Source\setup\Setup.cmd once.
 pause
 exit /b 1
)
echo Starting Maya 5.0. This window belongs to her: when you close it, she stops.
echo This version is new. If something is wrong, close it and start Maya 4.0 or 3.1 instead.
echo She never starts a stream by herself.
echo.
".venv\Scripts\python.exe" -B Source\python\keeper.py %*
if errorlevel 1 pause
