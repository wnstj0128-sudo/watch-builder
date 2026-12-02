@echo off
setlocal
set PROJECT_ROOT=%~dp0..
set BACKEND_ROOT=%PROJECT_ROOT%\backend
set ADB=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe

echo Watch Builder local development
echo Project: %PROJECT_ROOT%

if not exist "%ADB%" (
  echo adb not found: %ADB%
  exit /b 1
)

echo.
echo Android devices:
"%ADB%" devices

echo.
echo Applying adb reverse tcp:8001 tcp:8001
"%ADB%" reverse tcp:8001 tcp:8001
"%ADB%" reverse --list

echo.
echo Port 8001 status:
netstat -ano | findstr ":8001"

echo.
echo Starting backend. Keep this window open.
call "%PROJECT_ROOT%\scripts\run_local_backend.cmd"
