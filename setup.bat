@echo off
cd /d "%~dp0"
set PIP_CACHE_DIR=E:\pip_cache
echo Creating virtual environment...
if not exist .venv\Scripts\python.exe py -3.11 -m venv .venv 2>nul
if not exist .venv\Scripts\python.exe python -m venv .venv
if not exist .venv\Scripts\python.exe goto fail
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fail
if not exist .env copy .env.example .env
echo.
echo Setup finished. Fill in the .env file, save it, then run run.bat
notepad .env
pause
exit /b 0
:fail
echo Setup failed. Please copy the error shown above and send it to Claude.
pause
exit /b 1
