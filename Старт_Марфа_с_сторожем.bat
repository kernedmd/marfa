@echo off
chcp 65001 >nul
cd /d C:\Marfa
if exist "C:\Marfa\venv\Scripts\python.exe" (
  set "PY=C:\Marfa\venv\Scripts\python.exe"
) else (
  set "PY=python"
)
start "" /b "%PY%" "C:\Marfa\scripts\ears_watchdog.py"
"%PY%" "C:\Marfa\start_marfa.py"
