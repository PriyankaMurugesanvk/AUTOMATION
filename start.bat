@echo off
rem Starts the Python API and the React dashboard in two windows
cd /d "%~dp0"
start "Tech News API" cmd /k "cd backend && .venv\Scripts\uvicorn app.main:app --port 8000"
start "Tech News Dashboard" cmd /k "cd frontend && npm run dev"
