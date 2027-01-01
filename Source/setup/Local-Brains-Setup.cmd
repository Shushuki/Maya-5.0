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
echo Close Maya first. This downloads two models, together about 14 GB:
echo  fast   llama3.1:8b   about 4.9 GB
echo  heavy  qwen2.5:14b   about 9 GB
echo After this, heavy is the brain Maya starts with. DEFAULT_BRAIN in ..\Config\.env changes that.
pause
..\.venv\Scripts\python.exe -m pip install --upgrade --disable-pip-version-check langchain-ollama
if errorlevel 1 echo langchain-ollama could not be installed. Maya then talks to Ollama directly, which works the same.
ollama pull llama3.1:8b
if errorlevel 1 goto failed
ollama pull qwen2.5:14b
if errorlevel 1 goto failed
echo.
echo Optional: qwen2.5vl:7b, about 6 GB, another model to look through the webcam. It reads small text better,
echo but next to the language model it does not fit on a 16 GB graphics card, so every look takes longer.
choice /c YN /m "Download it too"
if errorlevel 2 goto ready
ollama pull qwen2.5vl:7b
if errorlevel 1 echo That one did not work. Faster-Vision.cmd can try it again.
echo To use it, put WEBCAM_VISION_MODEL=qwen2.5vl:7b in ..\Config\.env.
:ready
echo Done. Start Maya and say: switch your brain to fast.
echo To remove a model again: ollama rm qwen2.5:14b
pause
exit /b 0
:failed
echo Download failed. Check the internet and that Ollama is running, then run this again. It goes on where it stopped.
pause
exit /b 1
