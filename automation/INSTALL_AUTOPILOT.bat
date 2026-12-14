@echo off
REM One click: repair the daily 11:00 Windows task, then run a full cycle now.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_daily_task.ps1"
if errorlevel 1 (
  echo.
  echo Could not register the task. You can still use START_AUTOPILOT.bat
  pause
  exit /b 1
)
echo.
echo Running the first cycle now (this can take several minutes)...
call "%~dp0RUN_HARMONY_SEO.bat" auto --pause
