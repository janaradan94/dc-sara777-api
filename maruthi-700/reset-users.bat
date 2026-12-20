@echo off
setlocal
cd /d "%~dp0"
if not exist ".env" (
  echo Missing .env - run setup.bat first.
  pause
  exit /b 1
)
for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
  if "%%A"=="DATABASE_URL" set "DB_URL=%%B"
)
set "PSQL=C:\Program Files\PostgreSQL\16\bin\psql.exe"
if not exist "%PSQL%" set "PSQL=psql"
echo This will DELETE all users, deposits, withdrawals, orders, wallet adjustments, and OTPs.
pause
"%PSQL%" "%DB_URL%" -f db\reset_users.sql
pause
