@echo off
cd /d %~dp0
REM First time only:  python -m pip install pyvisa
python pam_power_control.py
if errorlevel 1 pause
