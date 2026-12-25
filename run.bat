@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher "py" was not found. Install Python 3.10 or newer.
  pause
  exit /b 1
)
echo Installing or checking required packages...
py -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed.
  pause
  exit /b 1
)
echo Starting Fisch Screen Assistant...
py main.py
if errorlevel 1 pause
