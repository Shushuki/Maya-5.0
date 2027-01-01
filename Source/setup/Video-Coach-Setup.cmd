@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
echo Recordings in English already work. This adds Norwegian and other languages, about 480 MB.
..\.venv\Scripts\python.exe -B setup\video_coach_setup.py
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo.
echo That did not work completely. Read the lines above and run this again.
pause
exit /b 1
