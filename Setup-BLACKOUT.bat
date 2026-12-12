@echo off
setlocal enabledelayedexpansion
title PROJECT BLACKOUT - One-Click Setup
color 0B
cd /d "%~dp0"

echo ============================================================
echo    PROJECT BLACKOUT  -  One-Click Setup (Laptop Receiver)
echo ============================================================
echo.
echo   This sets everything up automatically. Just wait a moment.
echo.

REM --- 1) Find Python -----------------------------------------------------
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY ( python --version >nul 2>&1 && set "PY=python" )
if not defined PY (
  echo   [X] Python is not installed on this laptop.
  echo.
  echo       Opening the download page now. Please:
  echo         1. Download Python 3.11 or newer
  echo         2. IMPORTANT: tick "Add python.exe to PATH" during install
  echo         3. Run this Setup again
  echo.
  start "" "https://www.python.org/downloads/"
  pause
  exit /b 1
)
echo   [OK] Found Python: !PY!

REM --- 2) Create a private environment -----------------------------------
if not exist ".venv\Scripts\python.exe" (
  echo   [..] Creating a private Python environment...
  !PY! -m venv ".venv"
)
set "VENV_PY=%~dp0.venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
  echo   [X] Could not create the environment. Please re-run Setup.
  pause
  exit /b 1
)
echo   [OK] Environment ready.

REM --- 3) Install components ---------------------------------------------
echo   [..] Installing components (first time can take a few minutes)...
"%VENV_PY%" -m pip install --upgrade pip >nul 2>&1
"%VENV_PY%" -m pip install -r "desktop\requirements.txt"
if errorlevel 1 (
  echo   [X] Some components failed to install.
  echo       Check your internet connection and run Setup again.
  pause
  exit /b 1
)
echo   [OK] All components installed.

REM --- 4) Desktop shortcut ----------------------------------------------
echo   [..] Adding a shortcut to your Desktop...
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $s=$w.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\PROJECT BLACKOUT.lnk'); $s.TargetPath=(Join-Path (Get-Location) 'Start-BLACKOUT.bat'); $s.WorkingDirectory=(Get-Location).Path; $s.IconLocation='shell32.dll,167'; $s.Save()" >nul 2>&1
echo   [OK] Desktop shortcut created: "PROJECT BLACKOUT".

echo.
echo ============================================================
echo    All done!  Starting PROJECT BLACKOUT now...
echo    (From now on, just double-click the Desktop shortcut.)
echo ============================================================
timeout /t 2 >nul
start "" "%~dp0.venv\Scripts\pythonw.exe" -m desktop.src.main
exit /b 0
