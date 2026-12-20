@echo off
setlocal
set "TARGET=%LOCALAPPDATA%\ShopSphere\frontend"
robocopy "%~dp0frontend" "%TARGET%" /E /XD node_modules .next >nul
if errorlevel 8 exit /b 1
cd /d "%TARGET%" || exit /b 1
if not exist node_modules\.bin\next.cmd goto install
fc /b package-lock.json .installed-lock >nul 2>&1
if not errorlevel 1 goto launch
:install
call npm ci --no-audit --no-fund || exit /b 1
copy /y package-lock.json .installed-lock >nul
:launch
call npm run dev -- --hostname 127.0.0.1
