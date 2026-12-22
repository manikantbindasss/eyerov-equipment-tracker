@echo off
setlocal
cd /d "%~dp0"

if "%1"=="--docker" (
  echo Starting EyeROV Equipment Tracker with Docker...
  docker compose up --build
  exit /b
)

if not exist ".venv" (
  echo Creating Python virtual environment...
  python -m venv .venv
)

call ".venv\Scripts\activate.bat"
echo Installing dependencies...
pip install --quiet -r requirements.txt

echo.
echo =====================================================
echo   EyeROV Equipment Tracker is starting!
echo   App URL:   http://localhost:8000
echo   API Docs:  http://localhost:8000/docs
echo   Login:     operator / eyerov123   (or admin / admin123)
echo.
echo   TIP: Open http://localhost:8000 in TWO browser windows
echo   side by side to demo live WebSocket updates!
echo =====================================================
echo.

start "" http://localhost:8000
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
