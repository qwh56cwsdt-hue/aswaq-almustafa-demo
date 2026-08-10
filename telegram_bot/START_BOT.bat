@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Installing bot dependency...
python -m pip install -r requirements.txt -q
echo Starting Telegram bot...
python bot.py
pause
