@echo off
REM Telegram Bot Auto-Start Script
REM Starts the bot and restarts it if it crashes

cd /d "C:\Users\Penguin8n\CODEX--\CODEX--"

:LOOP
echo [%DATE% %TIME%] Starting Telegram Bot...
python telegram_bot_fixed.py

echo [%DATE% %TIME%] Bot stopped. Restarting in 5 seconds...
timeout /t 5 /nobreak > nul

goto LOOP
