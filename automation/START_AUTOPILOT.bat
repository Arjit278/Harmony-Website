@echo off
REM Starts the always-on SEO autopilot with no console window.
REM It runs daily at the time in config.json (11:00), weekly on Monday,
REM and catches up immediately if the site has not been updated in 20 hours.
REM
REM Stop it with:  taskkill /FI "WINDOWTITLE eq autopilot*"  (or Task Manager)
REM Logs:         automation\logs\autopilot.log
REM Heartbeat:    automation\data\autopilot.json
setlocal EnableExtensions
set "HERE=%~dp0"
set "PYW=%HERE%..\..\.venv\Scripts\pythonw.exe"
if not exist "%PYW%" set "PYW=pythonw"

start "Harmony SEO Autopilot" /b "%PYW%" -X utf8 "%HERE%autopilot.py"
echo.
echo Harmony SEO autopilot started in the background.
echo   daily at 11:00 · weekly on Monday · catch-up if stale
echo   log: %HERE%logs\autopilot.log
echo.
timeout /t 4 >nul
