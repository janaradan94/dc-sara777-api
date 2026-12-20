@echo off
cd /d "%~dp0"
title DC SARA777 - reset a user's password
if not exist ".venv\Scripts\python.exe" (
  echo Please double-click setup.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" scripts\reset_password.py
echo.
pause
