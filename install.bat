@echo off
chcp 65001 >nul
title تثبيت أسواق المصطفى
echo ========================================
echo   أسواق المصطفى - نظام الكاشير
echo   التثبيت الأول / التحديث
echo ========================================
echo.
echo ملاحظة: بياناتك في مجلد data\ ولن تُمس عند التحديث
echo.

if not exist "data" mkdir data
if not exist "backups" mkdir backups
if not exist "updates" mkdir updates

if exist "AswaqAlMustafa.exe" (
    echo تشغيل البرنامج...
    start "" "AswaqAlMustafa.exe"
) else if exist "venv\Scripts\python.exe" (
    echo تشغيل من Python...
    start "" venv\Scripts\python.exe run.py
) else (
    echo يرجى تنزيل AswaqAlMustafa.exe أو تثبيت Python
    pause
)
