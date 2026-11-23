@echo off
title CareAI SaaS Platform Launcher
echo ========================================================
echo Starting CareAI Healthcare SaaS Platform
echo ========================================================
echo.

set ROOT=%~dp0
cd /d "%ROOT%"

echo 1. Launching CareAI Backend API on http://127.0.0.1:8000 and 8001...
start "CareAI Backend Server" cmd /k "cd /d %ROOT% && backend\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload --app-dir backend"

timeout /t 2 /nobreak >nul

echo 2. Launching CareAI Frontend on http://localhost:5174...
start "CareAI Frontend Client" cmd /k "cd /d %ROOT%\frontend && npm run dev"

echo.
echo ========================================================
echo CareAI is running!
echo Frontend: http://localhost:5174
echo Backend:  http://127.0.0.1:8000/docs
echo ========================================================
echo Press any key to exit this launcher window (servers keep running)...
pause >nul

