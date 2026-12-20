@echo off
setlocal
cd /d "%~dp0"
title DC SARA777 - Setup
echo.
echo  ==========================================
echo    DC SARA777 - one-time setup
echo  ==========================================
echo.

echo  [1/5] Checking Python...
where python >nul 2>nul
if errorlevel 1 goto nopython
python --version

echo  [2/5] Checking PostgreSQL...
set "PGBIN="
for /d %%D in ("C:\Program Files\PostgreSQL\*") do if exist "%%~D\bin\psql.exe" set "PGBIN=%%~D\bin"
if not defined PGBIN goto nopg
echo         Found: %PGBIN%

echo  [3/5] Installing app packages (1-2 minutes)...
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto fail
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto fail

echo  [4/5] Creating the database...
set /p "PGPASSWORD=        Type your PostgreSQL password and press Enter: "
echo         Entered PostgreSQL password: %PGPASSWORD%
"%PGBIN%\psql.exe" -U postgres -h localhost -d postgres -tAc "SELECT 1" >nul 2>nul
if errorlevel 1 goto badpass
"%PGBIN%\psql.exe" -U postgres -h localhost -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='maruthi700'" | findstr "1" >nul
if errorlevel 1 goto createdb
echo         The database "maruthi700" already exists - keeping its data.
goto schema

:createdb
"%PGBIN%\createdb.exe" -U postgres -h localhost maruthi700
if errorlevel 1 goto fail

:schema
"%PGBIN%\psql.exe" -U postgres -h localhost -d maruthi700 -q -v ON_ERROR_STOP=1 -f db\schema.sql
if errorlevel 1 goto fail
echo         Tables ready.

echo  [5/5] Saving settings...
".venv\Scripts\python.exe" scripts\write_env.py
if errorlevel 1 goto fail
echo.
echo  ==========================================
echo    Setup complete!  Now double-click run.bat
echo.
echo    User app : http://localhost:8000
echo    Admin app: http://localhost:9000  (username admin, password admin123)
echo    (change it with change-admin-password.bat)
echo  ==========================================
echo.
pause
exit /b 0

:nopython
echo.
echo  Python is not installed. Install Python 3.12 from https://www.python.org/downloads/
echo  IMPORTANT: on the first installer screen tick "Add python.exe to PATH". Then run setup.bat again.
pause
exit /b 1

:nopg
echo.
echo  PostgreSQL is not installed. Install it from https://www.postgresql.org/download/windows/
echo  Remember the password you choose during installation. Then run setup.bat again.
pause
exit /b 1

:badpass
echo.
echo  Could not log in to PostgreSQL. Either the password is wrong or PostgreSQL is not running.
echo  Check the password and run setup.bat again.
echo  Forgot it? Right-click reset-postgres-password.bat and choose "Run as administrator".
pause
exit /b 1

:fail
echo.
echo  Something went wrong above. Take a screenshot of this window and send it.
pause
exit /b 1
