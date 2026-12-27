@echo off
setlocal
cd /d "%~dp0"
py -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
  echo Package installation failed.
  pause
  exit /b 1
)
py -m PyInstaller --noconfirm --clean --onefile --windowed --name ZeroClient --collect-all mss --collect-all PIL --collect-all keyring --collect-all pynput --collect-all numpy --collect-all webview --add-data "web;web" --add-data "assets;assets" main.py
if errorlevel 1 (
  echo Build failed.
  pause
  exit /b 1
)
echo.
echo Build complete: dist\ZeroClient.exe
pause
