@echo off
setlocal
cd /d "%~dp0"
echo Close Maya before continuing. This changes the private Open-LLM-VTuber renderer only.
echo Select your authorized Live2D SDK for Web ZIP and your own model3.json export.
echo Setup downloads verified WebSDK sources and may fetch a temporary Node 24 build tool.
echo See Source\avatar\README.md for licenses and offline setup.
py -3.11 "Source\avatar\setup_openllm.py"
set "result=%ERRORLEVEL%"
pause
exit /b %result%
