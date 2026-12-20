@echo off
setlocal
cd /d "%~dp0"
title DC SARA777 - phone link (keep this window open)
echo.
echo  This makes a temporary https:// link to the app running on this computer,
echo  so phones can open it on mobile data too (not only on the same Wi-Fi).
echo.
echo  1. Keep the "run" window open (the app must be running).
echo  2. Wait below for a line like:  https://something-random.trycloudflare.com
echo  3. Users open that link. (The admin app is never shared - open it on this computer.)
echo.
echo  Anyone who has the link can open the app while this window is open.
echo  Close this window to switch the link off. You get a new link each time.
echo.

set "CF=cloudflared"
where cloudflared >nul 2>nul
if not errorlevel 1 goto run
set "CF=%ProgramFiles%\cloudflared\cloudflared.exe"
if exist "%CF%" goto run
set "CF=%ProgramFiles(x86)%\cloudflared\cloudflared.exe"
if exist "%CF%" goto run

echo  Installing Cloudflare's free tunnel tool - one time only...
winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements
if errorlevel 1 goto noinstall
echo.
echo  Installed. Please close this window and double-click phone-link.bat again.
pause
exit /b

:noinstall
echo.
echo  Could not install it automatically. Install "cloudflared" from
echo  https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/
echo  then double-click phone-link.bat again.
pause
exit /b

:run
"%CF%" tunnel --url http://localhost:8000
echo.
echo  The phone link stopped.
pause
