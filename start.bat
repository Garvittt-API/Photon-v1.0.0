@echo off
echo ========================================
echo   ContextWeaver - Starting Services
echo ========================================
echo.

REM Check if .venv exists
if not exist ".venv" (
    echo Creating virtual environment...
    python -m venv .venv
)

REM Activate venv
call .venv\Scripts\activate.bat

REM Install dependencies
echo Installing dependencies...
pip install -q -e ".[dev]"
pip install -q -r frontend\requirements.txt

echo.
echo Starting API server on http://localhost:8000
start "ContextWeaver API" cmd /c "uvicorn contextweaver.main:app --reload --host 0.0.0.0 --port 8000"

REM Wait for API to start
timeout /t 3 /nobreak > nul

echo Starting Frontend on http://localhost:8501
start "ContextWeaver Frontend" cmd /c "streamlit run frontend\app.py --server.port 8501"

echo.
echo ========================================
echo   Services Started!
echo   API:      http://localhost:8000
echo   Frontend: http://localhost:8501
echo   Docs:     http://localhost:8000/docs
echo ========================================
echo.
pause
