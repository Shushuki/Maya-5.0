@echo off
title Maya TikTok simulator
curl -s -o nul --max-time 3 http://127.0.0.1:21300/state
if errorlevel 1 (
 echo Maya is not running. Start Maya 5.0 first, then open this again.
 pause
 exit /b 1
)
start "" http://127.0.0.1:21300/simulator
