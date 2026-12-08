@echo off
title Athenura Insurance Claims - Start All (Backend + Frontend)
echo ============================================================================
echo   Athenura Insurance Claims Analytics - Starting Backend and Frontend
echo ============================================================================
echo.

echo [1/3] Starting Backend API on http://127.0.0.1:8000 ...
start "Athenura Backend API" cmd /k "python "%~dp0backend\app.py""

timeout /t 2 /nobreak >nul

echo [2/3] Starting Frontend Server on http://127.0.0.1:3000 ...
start "Athenura Frontend UI" cmd /k "python -m http.server 3000 --bind 127.0.0.1 --directory "%~dp0frontend""

timeout /t 2 /nobreak >nul

echo [3/3] Opening http://127.0.0.1:3000 in your browser...
start "" "http://127.0.0.1:3000"

echo.
echo Both Backend (8000) and Frontend (3000) are running!
echo Close the two opened terminal windows whenever you want to stop them.
pause
