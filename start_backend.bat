@echo off
title Nizam-e-Qanoon Backend
color 0A

echo ============================================================
echo   Nizam-e-Qanoon -- Starting Backend
echo ============================================================
echo.

cd /d "%~dp0"

:: Start Docker containers (PostgreSQL + Qdrant)
echo [1/5] Starting Docker containers (PostgreSQL + Qdrant)...
docker compose up -d postgres qdrant
if %errorlevel% neq 0 (
    echo.
    echo ERROR: Docker failed. Make sure Docker Desktop is running.
    pause
    exit /b 1
)

:: Wait for PostgreSQL to be ready
echo [2/5] Waiting for PostgreSQL to be ready...
timeout /t 5 /nobreak >nul

cd /d "%~dp0backend"

:: Check virtual environment
if not exist "venv\Scripts\activate.bat" (
    echo [3/5] Creating Python virtual environment...
    python -m venv venv
) else (
    echo [3/5] Virtual environment found.
)

:: Activate venv
call venv\Scripts\activate.bat

:: Install dependencies
echo [4/5] Installing dependencies...
pip install -r requirements.txt --quiet

:: Test database connection
echo [5/5] Testing database connection...
python test_connection.py
if %errorlevel% neq 0 (
    echo.
    echo ERROR: Cannot connect to database.
    echo Make sure Docker Desktop is running and containers are up.
    echo Run: docker compose up -d postgres
    pause
    exit /b 1
)

:: Seed the database
echo.
echo Seeding database (procedural guides + document templates)...
python -m app.db.seed

:: Start the server
echo.
echo ============================================================
echo   Starting FastAPI server on http://localhost:8000
echo   API Docs: http://localhost:8000/api/docs
echo   Press Ctrl+C to stop
echo ============================================================
echo.
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

pause
