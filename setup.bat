@echo off
REM Setup Telegram Bot 24/7 - English version
title Telegram Bot Setup

echo.
echo ========================================
echo   Telegram Bot 24/7 Setup
echo ========================================
echo.
echo Creating Windows Scheduled Task...
echo.

cd /d "%~dp0"

schtasks /create /tn "TelegramBot" /tr "wscript.exe \"%~dp0start_bot_hidden.vbs\"" /sc onstart /ru "SYSTEM" /rl highest /f

if %ERRORLEVEL% EQU 0 (
    cls
    echo.
    echo ========================================
    echo   SUCCESS! Task created.
    echo ========================================
    echo.
    echo Task created:
    echo   Name: TelegramBot
    echo   Trigger: At system startup
    echo   Run as: SYSTEM (highest privileges)
    echo.
    echo The bot will start automatically on next boot.
    echo.
    echo ========================================
    echo   Management Commands
    echo ========================================
    echo.
    echo Check status:
    echo   schtasks ^/query /tn "TelegramBot"
    echo.
    echo Start now:
    echo   schtasks ^/run /tn "TelegramBot"
    echo.
    echo Stop:
    echo   schtasks ^/end /tn "TelegramBot"
    echo.
    echo Delete:
    echo   schtasks ^/delete /tn "TelegramBot" /f
    echo.
    echo ========================================
    echo.
    pause
) else (
    cls
    echo.
    echo ========================================
    echo   ERROR: Setup failed
    echo ========================================
    echo.
    echo You need Administrator privileges.
    echo.
    echo Please:
    echo   1. Close this window
    echo   2. Right-click on setup_en.bat
    echo   3. Select "Run as administrator"
    echo.
    echo ========================================
    echo.
    pause
)
