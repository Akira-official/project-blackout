@echo off
title PROJECT BLACKOUT - Restart
color 0E
cd /d "%~dp0"

echo   Restarting the PROJECT BLACKOUT backend...

REM Stop any running instance (matches the receiver process).
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'desktop.src.main' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1

timeout /t 2 >nul

if not exist ".venv\Scripts\pythonw.exe" (
  echo   Setup not found - launching Setup instead...
  call "%~dp0Setup-BLACKOUT.bat"
  exit /b 0
)

start "" "%~dp0.venv\Scripts\pythonw.exe" -m desktop.src.main
echo   Done. BLACKOUT is starting again in your system tray.
timeout /t 2 >nul
exit /b 0
