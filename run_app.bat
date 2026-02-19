@echo off
echo ===========================================
echo   Starting Fraud Detection System
echo ===========================================

echo.
echo [1/1] Launching Backend + Frontend (Python API on port 8001)...
echo   The frontend UI is served directly by the backend.
echo.

cd /d "%~dp0backend"
call venv\Scripts\activate
echo.
echo   Backend starting... Please wait...
echo   Open http://localhost:8001 in your browser.
echo ===========================================
echo.
start http://localhost:8001
uvicorn main:app --reload --port 8001
