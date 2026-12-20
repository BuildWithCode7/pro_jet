@echo off
cd /d "%~dp0backend"
set PYTHONPATH=.
echo =========================================================================
echo Starting ShopSphere E-Commerce ^& Support FastAPI Backend (Port 8000)
echo Interactive API Documentation: http://localhost:8000/docs
echo =========================================================================
set "PYTHON=python"
if exist "%LOCALAPPDATA%\ShopSphere\venv\Scripts\python.exe" set "PYTHON=%LOCALAPPDATA%\ShopSphere\venv\Scripts\python.exe"
"%PYTHON%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
pause
