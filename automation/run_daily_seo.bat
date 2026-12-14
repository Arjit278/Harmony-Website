@echo off
REM Called by the Windows scheduled task "Harmony SEO Daily 11AM".
REM Delegates to the new pipeline. --mode auto means:
REM   Monday  -> full weekly cycle (3 articles, 6 refreshes, backlinks)
REM   other   -> light daily run (1 article, 1 refresh)
setlocal EnableExtensions
set "PYTHONIOENCODING=utf-8"
call "%~dp0RUN_HARMONY_SEO.bat" auto
exit /b %ERRORLEVEL%
