@echo off
title Hava Trafik Kontrol Simulatoru
cd /d "%~dp0air-traffic-control-simulator"
call .venv\Scripts\activate.bat
python main.py
pause
