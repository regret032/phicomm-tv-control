@echo off
cd /d "%~dp0"
rem ===== Change to your TV box LAN IP (placeholder) =====
set BOX_IP=192.168.1.100
rem =====================================================
set ADB=%~dp0platform-tools\adb.exe
if not exist "%ADB%" set ADB=adb
set SCRCPY=%~dp0scrcpy\scrcpy.exe
if not exist "%SCRCPY%" set SCRCPY=scrcpy
"%ADB%" connect %BOX_IP%:5555 >nul
rem Android 7 has no scrcpy audio forwarding, --no-audio is required
"%SCRCPY%" -s %BOX_IP%:5555 --no-audio --stay-awake --window-title "TV Box"
if errorlevel 1 pause
