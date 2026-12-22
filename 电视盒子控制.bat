@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem Open the control menu. Edit BOX_IP in tv_control.py first.
python tv_control.py
if errorlevel 1 pause
