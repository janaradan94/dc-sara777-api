@echo off
setlocal
title DC SARA777 - Stop running servers
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /R /C:":8000 .*LISTENING" /C:":9000 .*LISTENING"') do (
  taskkill /PID %%p /F >nul 2>nul
)
echo Stopped processes on ports 8000 and 9000.
pause
