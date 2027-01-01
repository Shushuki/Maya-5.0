@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
echo Close Maya first. Fetching the readers for YouTube and TikTok.
..\.venv\Scripts\python.exe -m pip install --upgrade --disable-pip-version-check "youtube-transcript-api>=1.2,<2" yt-dlp
if errorlevel 1 echo The download failed. Videos do not work yet. Check the internet and run this again.
echo.
echo Fetching the reader for the TikTok live chat.
..\.venv\Scripts\python.exe -m pip install --upgrade --disable-pip-version-check "TikTokLive>=6.6"
if errorlevel 1 echo The chat reader could not be installed. Live video works without it.
echo.
..\.venv\Scripts\python.exe -B setup\video_setup.py
echo.
..\.venv\Scripts\python.exe -B python\vault.py
pause
