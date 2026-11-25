@echo off
cd /d "%~dp0backend"
set PYTHONPATH=.
echo =========================================================================
echo Starting Document Operations FastAPI Backend on http://localhost:8000
echo Interactive API Documentation: http://localhost:8000/docs
echo =========================================================================
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
pause
