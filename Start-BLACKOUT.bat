@echo off
title PROJECT BLACKOUT
cd /d "%~dp0"

REM If setup hasn't run yet, run it first.
if not exist ".venv\Scripts\pythonw.exe" (
  echo First-time setup needed. Launching Setup...
  call "%~dp0Setup-BLACKOUT.bat"
  exit /b 0
)

REM Launch silently in the system tray (no console window).
start "" "%~dp0.venv\Scripts\pythonw.exe" -m desktop.src.main
exit /b 0
