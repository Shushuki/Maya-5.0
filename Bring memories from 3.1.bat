@echo off
setlocal
title Bring memories from Maya 3.1
cd /d "%~dp0"
echo Maya 5.0 gets what 3.1 remembers and 5.0 does not have yet. 3.1 stays as it is.
echo If you deleted something in 5.0 that 3.1 still has, it comes back.
echo.
".venv\Scripts\python.exe" -B Source\python\merge_memory.py Maya-3.1
echo.
set /p yes=Copy the new ones now? Type y and press Enter: 
if /i "%yes%"=="y" ".venv\Scripts\python.exe" -B Source\python\merge_memory.py Maya-3.1 --do
echo.
pause
