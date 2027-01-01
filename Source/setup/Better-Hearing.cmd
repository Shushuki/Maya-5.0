@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd first.
 pause
 exit /b 1
)
echo This downloads a better speech recognition model, about 480 MB, and times it on this PC.
echo Close games first for a fair result.
pause
..\.venv\Scripts\python.exe -B python\hearing.py
if errorlevel 1 echo Something went wrong. Maya keeps the current model.
echo Restart Maya to use the result.
pause
