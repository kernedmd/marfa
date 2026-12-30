import subprocess
from pathlib import Path

# Белый список безопасных PyPI-пакетов (только популярные, проверенные)
SAFE_PACKAGES = {
    'mss', 'pillow', 'opencv-python', 'numpy', 'pandas', 'requests',
    'beautifulsoup4', 'lxml', 'pytesseract', 'pyaudio', 'sounddevice',
    'pygetwindow', 'pyautogui', 'keyboard', 'mouse', 'psutil',
    'schedule', 'colorama', 'tqdm', 'rich', 'click', 'typer',
    'fastapi', 'uvicorn', 'sqlalchemy', 'pydantic', 'httpx',
    'aiohttp', 'asyncio', 'threading', 'multiprocessing',
    'json', 'csv', 'xml', 'yaml', 'toml', 'pickle',
    'hashlib', 'base64', 'uuid', 'datetime', 'time', 'os', 'sys',
    're', 'math', 'random', 'collections', 'itertools', 'functools',
    'pathlib', 'shutil', 'tempfile', 'subprocess', 'logging',
    'unittest', 'pytest', 'coverage', 'flake8', 'black', 'mypy'
}

def try_heal(exception: Exception) -> str:
    '''
    Пытается автоматически починить типичные ошибки.
    Возвращает строку-отчёт, если починил, или пустую строку.
    '''
    err_msg = str(exception)
    err_type = type(exception).__name__

    if err_type in ("ModuleNotFoundError", "ImportError"):
        module_name = None
        
        # Безопасный поиск без regex
        for quote_char in [chr(39), chr(34)]:
            marker = "No module named " + quote_char
            start = err_msg.find(marker)
            if start != -1:
                start_idx = start + len(marker)
                end_idx = err_msg.find(quote_char, start_idx)
                if end_idx != -1:
                    module_name = err_msg[start_idx:end_idx]
                    break
        
        if not module_name:
            marker = "cannot import name "
            start = err_msg.find(marker)
            if start != -1:
                rest = err_msg[start + len(marker):]
                module_name = rest.split()[0].strip(chr(39) + chr(34))

        # Проверка на безопасные символы
        if module_name and all(c.isalnum() or c in "_-" for c in module_name):
            # Проверяем белый список
            if module_name not in SAFE_PACKAGES:
                return f"Модуль '{module_name}' не в белом списке безопасных пакетов. Установка отклонена."
            
            try:
                result = subprocess.run(
                    ["C:\\Marfa\\venv\\Scripts\\python.exe", "-m", "pip", "install", module_name],
                    capture_output=True, text=True, timeout=120, cwd="C:\\Marfa"
                )
                if result.returncode == 0:
                    return f"Установила отсутствующий модуль '{module_name}' (pip install). Ошибка устранена."
                else:
                    return f"Попытка установить '{module_name}' не удалась: {result.stderr[:150]}"
            except subprocess.TimeoutExpired:
                return f"Таймаут при установке '{module_name}' (120 сек)"
            except Exception as e:
                return f"Ошибка при установке '{module_name}': {e}"

    return ""
