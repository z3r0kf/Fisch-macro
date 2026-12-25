@echo off
setlocal
cd /d "%~dp0"
py -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
  echo Package installation failed.
  pause
  exit /b 1
)
py -m PyInstaller --noconfirm --clean --onefile --windowed --name FischScreenAssistant --collect-all mss --collect-all PIL main.py
if errorlevel 1 (
  echo Build failed.
  pause
  exit /b 1
)
echo.
echo Build complete: dist\FischScreenAssistant.exe
pause
