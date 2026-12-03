@echo off
echo Syncing ShopSphere Next.js frontend to C:\Users\heman\docops_frontend ...
robocopy "%~dp0frontend" "C:\Users\heman\docops_frontend" /E /XD node_modules .next >nul
cd /d "C:\Users\heman\docops_frontend"
echo =========================================================================
echo Starting ShopSphere Storefront Next.js Frontend on http://localhost:3000
echo =========================================================================
npm run dev
pause
