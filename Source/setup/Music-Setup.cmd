@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
echo Close Maya first. Fetching faster music and volume control.
..\.venv\Scripts\python.exe -m pip install --upgrade --disable-pip-version-check pycaw comtypes "spotipy>=2.24,<3" winrt-runtime winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Media.Control winrt-Windows.Storage.Streams
if errorlevel 1 (
 echo The download failed. Music control still works, only a little slower. Check the internet and try again.
 pause
 exit /b 1
)
..\.venv\Scripts\python.exe -B python\music.py
pause
