@echo off
setlocal
title ShopSphere Backend - 8000
set "PYTHONUNBUFFERED=1"
set "SHOPSPHERE_LOCAL_TRYON=0"
set "LOG_LEVEL=INFO"
cd /d "%~dp0backend" || exit /b 1
set "PYTHON=%LOCALAPPDATA%\ShopSphere\venv\Scripts\python.exe"
if not exist "%PYTHON%" set "PYTHON=python"
set "DATABASE_URL=sqlite+aiosqlite:///./shopsphere_dev.db"
rem Load the provider, model and tracing settings from backend\.env.
set "LLM_MODEL="
set "LLM_PROVIDER="
set "LANGFUSE_ENABLED="
powershell.exe -NoProfile -Command "try { $r=Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 http://127.0.0.1:8000/health; if ($r.Content -match 'shopsphere-ecommerce-support') {exit 0} } catch {}; exit 1"
if not errorlevel 1 (
    echo ShopSphere is already running at http://127.0.0.1:8000
    exit /b 0
)
echo Starting ShopSphere API at http://127.0.0.1:8000/docs
"%PYTHON%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --log-level info --access-log
