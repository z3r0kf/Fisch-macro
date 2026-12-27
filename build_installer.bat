@echo off
setlocal
cd /d "%~dp0"

echo Building Zero Client...
py -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
  echo Dependency installation failed.
  pause
  exit /b 1
)

py -m PyInstaller --noconfirm --clean --onefile --windowed --name ZeroClient --collect-all mss --collect-all PIL --collect-all keyring --collect-all pynput --collect-all numpy --collect-all webview --add-data "web;web" --add-data "assets;assets" main.py
if errorlevel 1 (
  echo Application build failed.
  pause
  exit /b 1
)

set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
  echo.
  echo Portable executable is ready: dist\ZeroClient.exe
  echo To create the installer, install Inno Setup 6 and run this script again.
  echo Download Inno Setup from https://jrsoftware.org/isinfo.php
  pause
  exit /b 0
)

"%ISCC%" installer\ZeroClient.iss
if errorlevel 1 (
  echo Installer compilation failed. The portable executable is still in dist\ZeroClient.exe.
  pause
  exit /b 1
)

echo.
echo Build complete:
echo   dist\ZeroClient.exe
echo   dist\installer\ZeroClient-Setup-0.1.0.exe
pause
