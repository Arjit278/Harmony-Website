@echo off
REM Double-click to connect the free backlink channels.
REM Tokens are checked live, saved to ClaudeAgent\.env, then the queue is rebuilt.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_backlinks.ps1"
if errorlevel 1 pause
