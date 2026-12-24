@echo off
setlocal
title ShopSphere Frontend - 3000
powershell.exe -NoProfile -Command "try { $r=Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 http://127.0.0.1:3000/; if ($r.Content -match 'ShopSphere') {exit 0} } catch {}; exit 1"
if not errorlevel 1 (
    echo ShopSphere is already running at http://127.0.0.1:3000
    exit /b 0
)
set "TARGET=%LOCALAPPDATA%\ShopSphere\frontend"
robocopy "%~dp0frontend" "%TARGET%" /E /R:2 /W:1 /XD node_modules .next >nul
if errorlevel 8 exit /b 1
cd /d "%TARGET%" || exit /b 1
if not exist node_modules\.bin\next.cmd goto install
fc /b package-lock.json .installed-lock >nul 2>&1
if not errorlevel 1 goto launch
:install
call npm ci --no-audit --no-fund || exit /b 1
copy /y package-lock.json .installed-lock >nul
:launch
call npm run dev -- --hostname 127.0.0.1 --port 3000
