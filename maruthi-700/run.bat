@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title DC SARA777 USER app - keep this window open
if not exist ".venv\Scripts\python.exe" goto nosetup
if not exist ".env" goto nosetup

netstat -ano | findstr /R /C:":8000 .*LISTENING" >nul 2>nul
if not errorlevel 1 (
  echo.
  echo  [ERROR] Port 8000 is already in use. Double-click stop-apps.bat first.
  echo.
  pause
  exit /b 1
)

netstat -ano | findstr /R /C:":9000 .*LISTENING" >nul 2>nul
if errorlevel 1 (
  start "DC SARA777 ADMIN app - keep this window open" ".venv\Scripts\python.exe" -m uvicorn app.main:admin_app --host 127.0.0.1 --port 9000
)

echo.
echo  DC SARA777 is starting...
echo    USER app  : http://localhost:8000
echo    ADMIN app : http://localhost:9000
echo.
start "" /min cmd /c "timeout /t 4 /nobreak >nul && start http://localhost:8000 && start http://localhost:9000"
".venv\Scripts\python.exe" -m uvicorn app.main:user_app --host 0.0.0.0 --port 8000
echo.
echo  The user app stopped.
pause
exit /b

:nosetup
echo.
echo  Please double-click setup.bat first.
pause
