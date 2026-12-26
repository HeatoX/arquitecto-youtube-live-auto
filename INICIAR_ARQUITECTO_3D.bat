@echo off
title El Arquitecto LIVE IA - Monopolio Cero
cd /d "%~dp0"
echo Iniciando servidor de El Arquitecto en http://127.0.0.1:8765 ...
echo (Solo abre el Panel Director para evitar audio doble con TikTok LIVE Studio)
start /b cmd /c "timeout /t 3 /nobreak >nul & start "" "http://127.0.0.1:8765/control""
python -m uvicorn server:app --host 127.0.0.1 --port 8765
pause