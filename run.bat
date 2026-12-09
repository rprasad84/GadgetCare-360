@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (echo Run setup.bat first. & pause & exit /b 1)
if not exist .env (echo .env is missing. Run setup.bat first. & pause & exit /b 1)
echo Starting the support chatbot. Your browser will open in about a minute...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_hidden.ps1"
exit /b 0
