@echo off
setlocal
cd /d "%~dp0.."
where ollama >nul 2>nul
if errorlevel 1 (
 echo Ollama was not found. Start the Ollama app and try again.
 pause
 exit /b 1
)
echo This downloads the faster vision model, about 3.3 GB.
pause
ollama pull qwen3-vl:4b-instruct
if errorlevel 1 (
 echo Download failed. Check that Ollama is running and try again.
 pause
 exit /b 1
)
echo Done. Maya uses it from the next look. No restart needed.
echo To free space you can remove the old one with: ollama rm qwen3-vl:4b
echo If you remove it, set VISION_MODEL=qwen3-vl:4b-instruct in ..\Config\.env first.
echo.
echo Optional: qwen2.5vl:7b, about 6 GB. It reads small text better, but it is slower, and next to the
echo language model it does not fit on a 16 GB graphics card. Ollama then keeps swapping them.
choice /c YN /m "Download it too"
if errorlevel 2 goto end
ollama pull qwen2.5vl:7b
if errorlevel 1 (
 echo Download failed. Run this again later.
 goto end
)
echo Done. To use it for the webcam, put WEBCAM_VISION_MODEL=qwen2.5vl:7b in ..\Config\.env and restart Maya.
:end
pause
