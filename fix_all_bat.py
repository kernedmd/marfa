import os
from pathlib import Path

# 1. Создаём scripts/start_throat.bat (чистый BAT, без вложенных кавычек)
scripts_dir = Path(r"C:\Marfa\scripts")
scripts_dir.mkdir(parents=True, exist_ok=True)

throat_bat = """@echo off
chcp 65001 >nul
cd /d C:\\Marfa
set PYTHONPATH=C:\\Marfa
echo [ГОРЛО] поднимаю слугу-горло (Silero v5_6_ru, CPU, порт 8084)...
venv\\Scripts\\python.exe -c "from core import throat; ok, note = throat.ensure_server(); print('ЖИВ' if ok else 'НЕ ОЖИЛ'); print(note)"
echo [ГОРЛО] слуга работает. Окно можно свернуть.
pause
"""

throat_file = scripts_dir / "start_throat.bat"
throat_file.write_text(throat_bat, encoding='utf-8')
print("✅ scripts/start_throat.bat создан")

# 2. Переписываем Старт_Марфа.bat (4 службы, вызов throat через отдельный скрипт)
start_bat = """@echo off
chcp 65001 >nul
title МАРФА - старт дома
cd /d C:\\Marfa

echo [1/4] Мозг 8082 (грузит 33 ГБ, ~90 сек)...
start "МАРФА мозг" cmd /k "cd /d C:\\Marfa && llama_new\\llama-server.exe -m models\\Qwen4-35B-A3B-Uncensored-AD-IQ4_XS.gguf --host 127.0.0.1 --port 8082 -ngl 0 -c 8192 -t 6 --no-reasoning-preserve"
echo     жду 90 сек...
timeout /t 90 /nobreak >nul

echo [2/4] Глаза 8083 (CUDA, -ngl 99 -c 4096)...
start "МАРФА глаза" cmd /k "cd /d C:\\Marfa && llama_cuda\\llama-server.exe -m models\\vlm\\Qwen2.5-VL-3B-Instruct-Q4_K_M.gguf --mmproj models\\vlm\\mmproj-Qwen2.5-VL-3B-Instruct-Q8_0.gguf -ngl 99 -c 4096 -t 2 --temp 0.1 --host 127.0.0.1 --port 8083"
echo     жду 30 сек...
timeout /t 30 /nobreak >nul

echo [3/4] Горло 8084 (Silero v5_6_ru, CPU)...
start "МАРФА горло" cmd /k "cd /d C:\\Marfa && scripts\\start_throat.bat"
echo     жду 15 сек...
timeout /t 15 /nobreak >nul

echo [4/4] Панель 5001 (с автозапуском Наблюдения)...
start "МАРФА панель" cmd /k "cd /d C:\\Marfa && set PYTHONPATH=C:\\Marfa && python web\\app.py"

echo.
echo  Готово. Открой: http://127.0.0.1:5001/chat
start "" http://127.0.0.1:5001/chat
pause
"""

start_file = Path(r"C:\Marfa\Старт_Марфа.bat")
start_file.write_text(start_bat, encoding='utf-8')
print("✅ Старт_Марфа.bat переписан (4 службы)")

# 3. Переписываем Стоп_Марфа.bat (5 шагов)
stop_bat = """@echo off
chcp 65001 >nul
title MARFA Stopper
rem ============================================================
rem  Стоп_Марфа.bat - полная остановка дома C:\\Marfa
rem  Гасит Мозг (8082), Глаза (8083), Горло (8084), Панель (5001).
rem  Сбрасывает состояние Наблюдения.
rem  Закрывает окна консоли "МАРФА ..." через PowerShell.
rem ============================================================

echo [MARFA] 1. Сброс состояния Наблюдения...
python -c "import json; from pathlib import Path; f=Path(r'C:\\Marfa\\data\\observer_state.json'); f.write_text(json.dumps({'on': False, 'period': 30.0, 'last_tick': None, 'count': 0}, ensure_ascii=False, indent=2), encoding='utf-8') if f.exists() else None" 2>nul
if errorlevel 1 (echo    - не сброшено) else (echo    - сброшено)

echo [MARFA] 2. Укладываю горло (Silero)...
python -c "from core import throat; print(throat.lay_to_rest())" 2>nul
if errorlevel 1 (echo    - горло не уложено) else (echo    - горло уложено)

echo [MARFA] 3. Убиваю llama-server.exe (Мозг + Глаза)...
taskkill /IM llama-server.exe /F >nul 2>&1
if errorlevel 1 (echo    - не запущен) else (echo    - остановлен)

echo [MARFA] 4. Убиваю python.exe (Панель + Горло)...
taskkill /IM python.exe /F >nul 2>&1
if errorlevel 1 (echo    - не запущен) else (echo    - остановлен)

echo [MARFA] 5. Закрываю окна консоли "МАРФА *"...
powershell -Command "Get-Process | Where-Object {$_.MainWindowTitle -like 'МАРФА*'} | Stop-Process -Force" 2>nul
echo    - окна закрыты

echo.
echo [MARFA] Дом остановлен.
timeout /t 2 /nobreak >nul
exit /b 0
"""

stop_file = Path(r"C:\Marfa\Стоп_Марфа.bat")
stop_file.write_text(stop_bat, encoding='utf-8')
print("✅ Стоп_Марфа.bat переписан (5 шагов)")
