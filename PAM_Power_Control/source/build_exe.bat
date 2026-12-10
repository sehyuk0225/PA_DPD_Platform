@echo off
cd /d %~dp0
set PYTHONUTF8=1
echo ============================================
echo  PAM_Power_Control v1.4.2 - EXE build
echo ============================================
python --version
if errorlevel 1 (
  echo [ERROR] Python not found. Install Python 3.9+ ^(check "Add to PATH"^).
  pause
  exit /b 1
)
python -m pip install --upgrade pyinstaller pyvisa
if errorlevel 1 (
  echo [ERROR] package install failed. Check proxy / pip settings.
  pause
  exit /b 1
)
set NAME=PAM_Power_Control_v1.4.2
python -m PyInstaller --noconfirm --clean --onedir --windowed --name "%NAME%" ^
  --hidden-import psu_panel --hidden-import site2 --collect-submodules pyvisa --copy-metadata pyvisa ^
  pam_power_control.py
if errorlevel 1 (
  echo [ERROR] Build failed.
  pause
  exit /b 1
)
powershell -NoProfile -Command "Compress-Archive -Force -Path 'dist\%NAME%' -DestinationPath 'dist\%NAME%-win64.zip'"
echo.
echo  DONE:  dist\%NAME%\%NAME%.exe
echo         dist\%NAME%-win64.zip  (give this zip to other PCs - unzip, run the exe inside)
echo.
pause
