@echo off
chcp 65001 >nul
cd /d C:\Marfa
set PYTHONPATH=C:\Marfa
echo [ГОРЛО] поднимаю слугу-горло (Silero v5_6_ru, CPU, порт 8084)...
venv\Scripts\python.exe -c "from core import throat; ok, note = throat.ensure_server(); print('ЖИВ' if ok else 'НЕ ОЖИЛ'); print(note)"
echo [ГОРЛО] слуга работает. Окно можно свернуть.
pause
