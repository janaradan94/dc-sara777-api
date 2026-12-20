@echo off
cd /d "%~dp0"
title DC SARA777 - change admin login
if not exist ".venv\Scripts\python.exe" (
  echo Please double-click setup.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" scripts\set_admin.py
echo.
pause
