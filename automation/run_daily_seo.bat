@echo off
setlocal
set PYTHONIOENCODING=utf-8
pushd "%~dp0.."
if not exist "automation\logs" mkdir "automation\logs"
echo ===== %DATE% %TIME% ===== >> "automation\logs\seo_daily.log"
python automation\publish_all.py >> "automation\logs\seo_daily.log" 2>&1
set RC=%ERRORLEVEL%
echo exit=%RC% >> "automation\logs\seo_daily.log"
popd
exit /b %RC%
