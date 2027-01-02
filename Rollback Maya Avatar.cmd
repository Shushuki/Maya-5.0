@echo off
setlocal
cd /d "%~dp0"
echo Close Maya before continuing. This changes the private Open-LLM-VTuber renderer only.
echo Your current renderer files will be kept as a disabled backup.
py -3.11 "Source\avatar\setup_openllm.py" --rollback
set "result=%ERRORLEVEL%"
pause
exit /b %result%
