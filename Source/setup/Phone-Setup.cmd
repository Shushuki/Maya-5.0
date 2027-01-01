@echo off
setlocal
cd /d "%~dp0.."
if not exist ..\.venv\Scripts\python.exe (
 echo Run setup\Setup.cmd inside your installation first.
 pause
 exit /b 1
)
echo This lets your own phone reach Maya, only inside your home network.
echo Windows asks for permission once, to open one port for devices on your own network.
pause
powershell -NoProfile -Command "try { Start-Process cmd -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList '/c netsh advfirewall firewall delete rule name=JarvisPhone & netsh advfirewall firewall add rule name=JarvisPhone dir=in action=allow protocol=TCP localport=8767 profile=private remoteip=localsubnet' } catch { exit 1 }"
if errorlevel 1 (
 echo Windows did not give permission. Nothing was changed.
 pause
 exit /b 1
)
powershell -NoProfile -Command "if ((Get-NetConnectionProfile).NetworkCategory -notcontains 'Private') { Write-Host 'NOTE: Windows calls your network Public. Open Settings, Network, your network, and choose Private. Otherwise the phone cannot reach this PC.' }"
..\.venv\Scripts\python.exe -B python\phone.py
pause
