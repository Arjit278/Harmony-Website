@echo off
REM Double-click this file to run the full SEO cycle.
REM It keeps the window open at the end so you can read the result.
REM You can also drag it nothing else - it needs no arguments.
cd /d "%~dp0"
call "%~dp0RUN_HARMONY_SEO.bat" auto --pause
