@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\Config\.env copy ..\Config\.env.example ..\Config\.env
if exist ..\.venv\Scripts\python.exe goto deps
if exist "%USERPROFILE%\AppData\Local\Python\pythoncore-3.11-64\python.exe" (
 "%USERPROFILE%\AppData\Local\Python\pythoncore-3.11-64\python.exe" -m venv ..\.venv
) else (
 py -3.11 -m venv ..\.venv || py -3.12 -m venv ..\.venv
)
if errorlevel 1 goto failed
:deps
set "P=..\.venv\Scripts\python.exe"
%P% -m pip install --upgrade pip || goto failed
%P% -m pip install -r setup\requirements.txt || goto failed
%P% -m playwright install firefox chromium || goto failed
%P% -B setup\prepare.py || goto failed
set "PYTHONPATH=python;setup;..\Tests"
%P% -m unittest -v test_core || goto failed
echo Ready. Open Ollama and start "Start Maya 5.0.bat".
pause
exit /b 0
:failed
echo Setup incomplete. See the error above and docs\README.md.
pause
exit /b 1
