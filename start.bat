@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 抖音续火花 · 本地控制台

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 start.py %*
) else (
  python start.py %*
)

echo.
echo 控制台已停止，或启动失败（可看 docs\QUICKSTART.md）。
pause
