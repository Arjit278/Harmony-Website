@echo off
REM ===========================================================================
REM  Harmony SEO - one command runner
REM
REM  Usage (from a terminal):
REM    RUN_HARMONY_SEO.bat              auto: weekly on Monday, daily otherwise
REM    RUN_HARMONY_SEO.bat weekly       3 new articles + 6 refreshes + backlinks
REM    RUN_HARMONY_SEO.bat daily        1 new article + 1 refresh
REM    RUN_HARMONY_SEO.bat full         weekly + AI trend sections + expansions
REM    RUN_HARMONY_SEO.bat dry          show the plan, change nothing
REM    RUN_HARMONY_SEO.bat audit        full live SEO + backlink audit
REM    RUN_HARMONY_SEO.bat plan         7-day trend plan only
REM    RUN_HARMONY_SEO.bat growth       traffic report from Search Console CSV
REM    RUN_HARMONY_SEO.bat quality      content-quality report
REM    RUN_HARMONY_SEO.bat expand       expand 3 thin articles with the LLM
REM    RUN_HARMONY_SEO.bat backlinks    rebuild the manual backlink queue
REM    RUN_HARMONY_SEO.bat status       which backlink channels are configured
REM    RUN_HARMONY_SEO.bat setup        connect Dev.to / Mastodon / Hashnode
REM    RUN_HARMONY_SEO.bat autopilot    start the always-on self-running loop
REM    RUN_HARMONY_SEO.bat install      register the daily 11:00 Windows task
REM
REM  Double-click START_HARMONY_SEO.bat to run a cycle in a window that stays.
REM ===========================================================================
setlocal EnableExtensions
chcp 65001 >nul

set "HERE=%~dp0"
set "ROOT=%HERE%.."
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
set "PYTHONUNBUFFERED=1"

REM Prefer the project virtualenv, fall back to whatever "python" is on PATH.
set "PY=%ROOT%\..\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

if not exist "%HERE%logs" mkdir "%HERE%logs"

set "SCRIPT=weekly_pipeline.py"
set "PARGS=--mode auto"
if /i "%~1"=="weekly" set "PARGS=--mode weekly"
if /i "%~1"=="daily" set "PARGS=--mode daily"
if /i "%~1"=="full" set "PARGS=--mode weekly --ai"
if /i "%~1"=="dry" set "PARGS=--mode auto --dry-run --offline"
if /i "%~1"=="audit" (
  set "SCRIPT=seo_audit.py"
  set "PARGS="
)
if /i "%~1"=="auditfast" (
  set "SCRIPT=seo_audit.py"
  set "PARGS=--offline"
)
if /i "%~1"=="plan" (
  set "SCRIPT=trends.py"
  set "PARGS="
)
if /i "%~1"=="growth" (
  set "SCRIPT=growth.py"
  set "PARGS="
)
if /i "%~1"=="quality" (
  set "SCRIPT=quality.py"
  set "PARGS="
)
if /i "%~1"=="expand" (
  set "SCRIPT=update_articles.py"
  set "PARGS=--expand 3 --limit 0 --skip-tools"
)
if /i "%~1"=="backlinks" (
  set "SCRIPT=backlinks.py"
  set "PARGS=--queue"
)
if /i "%~1"=="status" (
  set "SCRIPT=backlinks.py"
  set "PARGS=--status"
)

REM Commands that are not a Python run.
if /i "%~1"=="setup" (
  call "%HERE%SETUP_BACKLINKS.bat"
  exit /b %ERRORLEVEL%
)
if /i "%~1"=="autopilot" (
  call "%HERE%START_AUTOPILOT.bat"
  exit /b %ERRORLEVEL%
)
if /i "%~1"=="install" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%HERE%install_daily_task.ps1"
  exit /b %ERRORLEVEL%
)

for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "TS=%%i"
if "%TS%"=="" set "TS=manual"
set "LOG=%HERE%logs\run_%TS%.log"

pushd "%ROOT%"
echo ===== %DATE% %TIME% · %SCRIPT% %PARGS% ===== > "%LOG%"
"%PY%" -X utf8 "%HERE%%SCRIPT%" %PARGS% >> "%LOG%" 2>&1
set "RC=%ERRORLEVEL%"
echo exit=%RC% >> "%LOG%"
popd

copy /y "%LOG%" "%HERE%logs\latest.log" >nul 2>&1
type "%LOG%"

echo %* | findstr /i /c:"--pause" >nul && pause
exit /b %RC%
