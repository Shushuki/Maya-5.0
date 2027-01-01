@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
where ollama >nul 2>nul
if errorlevel 1 (
 echo Ollama was not found. Start the Ollama app and try again.
 pause
 exit /b 1
)
echo Close Maya first.
..\.venv\Scripts\python.exe -B setup\studio_setup.py check
if errorlevel 1 goto wrong
ollama show devstral:24b >nul 2>nul
if not errorlevel 1 (
 echo devstral:24b is already on this PC.
 goto settings
)
echo Now devstral:24b is downloaded, about 14 GB. It is free and runs only on this PC.
ollama pull devstral:24b
if errorlevel 1 goto failed
:settings
echo.
echo devstral:24b fills nearly the whole graphics card. For building that is fine.
echo For ordinary talking your usual brain is much quicker, so that one stays, unless you choose otherwise.
choice /c NY /t 30 /d N /m "Also use devstral for ordinary talking (N is recommended)"
if errorlevel 2 (
 ..\.venv\Scripts\python.exe -B setup\studio_setup.py talk
) else (
 ..\.venv\Scripts\python.exe -B setup\studio_setup.py
)
if errorlevel 1 goto wrong
echo.
echo Done. Start Maya 5.0 and say: build a simulation of a double pendulum.
pause
exit /b 0
:failed
echo Download failed. Check the internet and that Ollama is running, then run this again. It goes on where it stopped.
pause
exit /b 1
:wrong
echo Something went wrong. Send a picture of this window.
pause
exit /b 1
