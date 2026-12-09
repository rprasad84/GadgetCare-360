@echo off
cd /d "%~dp0"
echo ============================================================
echo  RESET CUSTOMER DATA
echo ============================================================
echo This will PERMANENTLY DELETE everything customers typed or created:
echo   - chat memory and history, carts, tickets, call requests, logs (data\app.db)
echo   - data\cart_queries.xlsx, support_callbacks.xlsx, chat_log.xlsx, escalations_log.xlsx
echo   - uploaded proof files (data\uploads)
echo.
echo It will NOT touch: products_catalog.xlsx, orders_master.xlsx, FAQ/policy documents, .env
echo.
set /p ok=Type YES (capital letters) to continue, anything else cancels: 
if not "%ok%"=="YES" (
    echo Cancelled. Nothing was deleted.
    pause
    exit /b 0
)
echo Stopping the chatbot first...
call stop.bat
if exist data\app.db del /q data\app.db
if exist data\cart_queries.xlsx del /q data\cart_queries.xlsx
if exist data\support_callbacks.xlsx del /q data\support_callbacks.xlsx
if exist data\chat_log.xlsx del /q data\chat_log.xlsx
if exist data\escalations_log.xlsx del /q data\escalations_log.xlsx
if exist data\uploads del /q data\uploads\*
echo.
echo Done. All customer data is cleared. Ticket numbers will start again from TKT-1.
echo Start the chatbot again with run.bat
pause
