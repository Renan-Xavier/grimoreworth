@echo off
chcp 65001 >nul
title Grimorio de Mercado - WoW Forever
cd /d "%~dp0"
echo ========================================================
echo   Grimorio de Mercado - WoW Forever (Auctionator Sync)
echo ========================================================
echo Abrindo http://localhost:3040 ...
start "" "http://localhost:3040"
if exist ".next\BUILD_ID" (
  npm run start
) else (
  npm run dev
)
pause
