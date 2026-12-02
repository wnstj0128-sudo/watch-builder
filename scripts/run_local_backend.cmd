@echo off
setlocal
set PROJECT_ROOT=%~dp0..
set BACKEND_ROOT=%PROJECT_ROOT%\backend
set LOG_DIR=%PROJECT_ROOT%\artifacts\logs
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
set PUBLIC_BASE_URL=http://127.0.0.1:8001
set LOCAL_ALLOW_REVIEW_MEDIA=true
cd /d "%BACKEND_ROOT%"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --access-log 1>>"%LOG_DIR%\backend-local.log" 2>&1
