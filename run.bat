@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher "py" was not found. Install Python 3.10 or newer.
  pause
  exit /b 1
)
echo Checking Zero Client dependencies...
py -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed.
  pause
  exit /b 1
)
echo Launching Zero Client...
py main.py
if errorlevel 1 pause
