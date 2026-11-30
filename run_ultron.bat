@echo off
title Ultron AI - Holographic Desktop Intelligence
cd /d "%~dp0"
"C:\Users\moham\AppData\Local\Programs\Python\Python311\python.exe" main.py %*
if %ERRORLEVEL% neq 0 (
    echo.
    echo Ultron exited with error code %ERRORLEVEL%.
    pause
)
