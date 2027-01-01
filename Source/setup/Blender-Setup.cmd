@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
..\.venv\Scripts\python.exe -B setup\blender_setup.py find
if not errorlevel 1 goto test
echo.
echo Blender is free, about 400 MB to download.
where winget >nul 2>nul
if errorlevel 1 goto byhand
choice /c YN /m "Install Blender now with winget, the installer of Windows"
if errorlevel 2 goto byhand
winget install --id BlenderFoundation.Blender -e --source winget
..\.venv\Scripts\python.exe -B setup\blender_setup.py find
if errorlevel 1 goto byhand
:test
echo.
..\.venv\Scripts\python.exe -B setup\blender_setup.py test
if errorlevel 1 goto wrong
echo.
echo Maya opens Blender by herself and builds there while you watch. That works now.
echo Optional: a small add-on, to use her in a Blender that you opened yourself.
echo Close Blender first when it is open.
choice /c YN /m "Install the add-on"
if errorlevel 2 goto done
..\.venv\Scripts\python.exe -B setup\blender_setup.py addon
if errorlevel 1 goto wrong
:done
echo.
echo Done. Start Maya 5.0 and say: make a dragon in Blender. Then watch.
pause
exit /b 0
:byhand
echo Get Blender from https://www.blender.org/download/ and run this again.
pause
exit /b 1
:wrong
echo Something went wrong. Send a picture of this window.
pause
exit /b 1
