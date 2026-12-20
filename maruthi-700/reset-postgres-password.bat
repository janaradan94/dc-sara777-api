@echo off
cd /d "%~dp0"
title Reset PostgreSQL password
net session >nul 2>&1
if errorlevel 1 (
  echo.
  echo  This needs administrator rights.
  echo  Close this window, RIGHT-CLICK reset-postgres-password.bat and choose "Run as administrator".
  echo.
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\reset_pg_password.ps1"
echo.
pause
