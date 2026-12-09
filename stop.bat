@echo off
echo Stopping the support chatbot...
powershell -NoProfile -ExecutionPolicy Bypass -Command "foreach ($p in 8000,8501) { Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } }"
echo Done.
timeout /t 3 >nul
