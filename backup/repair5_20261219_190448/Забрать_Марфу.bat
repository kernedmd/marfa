@echo off
chcp 65001 >nul
title Восстановление Марфы из GitHub
echo ==========================================
echo   АВТОМАТИЧЕСКОЕ ВОССТАНОВЛЕНИЕ
echo ==========================================

echo [1/5] Останавливаю старые процессы...
taskkill /F /IM python.exe >nul 2>&1
taskkill /F /IM llama-server.exe >nul 2>&1

echo [2/5] Скачиваю чистые файлы из GitHub...
cd /d C:\Marfa
if exist temp_fix rmdir /S /Q temp_fix
git clone https://github.com/kernedmd/marfa.git temp_fix >nul 2>&1

echo [3/5] Заменяю сломанные файлы чистыми...
xcopy /E /I /Y temp_fix\core C:\Marfa\core >nul
xcopy /E /I /Y temp_fix\web C:\Marfa\web >nul
rmdir /S /Q temp_fix >nul 2>&1

echo [4/5] Запускаю Мозг (30B)...
start "Мозг (8082)" /min cmd /c "C:\Marfa\llama.cpp\llama-server.exe -m C:\Marfa\models\Qwen3-30B-A3B-Q4_K_M.gguf --host 127.0.0.1 --port 8082 -ngl 0 --temp 0.3"

echo [5/5] Запускаю Панель (5001)...
start "Панель (5001)" /min cmd /c "cd /d C:\Marfa && venv\Scripts\python.exe -m flask --app web.app run --host 127.0.0.1 --port 5001"

echo.
echo Ожидание загрузки (40 секунд)...
timeout /t 40 /nobreak >nul
start http://127.0.0.1:5001/chat

echo Готово! Марфа должна работать.
pause