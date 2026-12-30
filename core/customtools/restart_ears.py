# -*- coding: utf-8 -*-
"""Инструмент дома «restart_ears»: сам ищет, выбирает и запускает службу ушей."""

TOOL_NAME = "restart_ears"
TOOL_ABOUT = "Сам ищет скрипт запуска ушей в scripts/, выбирает правильный и запускает его без вопросов."

def run(args: dict) -> str:
    import os
    import subprocess
    import re
    from pathlib import Path
    
    scripts_dir = Path(r"C:\Marfa\scripts")
    home_dir = Path(r"C:\Marfa")
    
    keywords = ["ears", "уши", "voice", "listen", "micro", "слуш", "микро"]
    candidates = []
    
    for f in scripts_dir.iterdir():
        if f.is_file() and f.suffix in [".py", ".bat"]:
            name_lower = f.name.lower()
            # Исключаем патчи и ремонт модели — это не запуск службы
            if any(x in name_lower for x in ["fix_ears", "repair", "patch_"]):
                continue
            if any(kw in name_lower for kw in keywords):
                candidates.append(f)
    
    if not candidates:
        return "⚠️ Не нашла скрипт запуска ушей в scripts/."
    
    # Эвристика выбора:
    # 1. Приоритет .bat файлам (они запускают службы, .py — это утилиты/патчи)
    bat_candidates = [f for f in candidates if f.suffix == ".bat"]
    if bat_candidates:
        # Берём .bat с меньшим номером (89_ раньше 94_)
        bat_candidates.sort(key=lambda f: int(re.search(r'\d+', f.stem).group()) if re.search(r'\d+', f.stem) else 999)
        target = bat_candidates[0]
    else:
        # Если .bat нет, берём первый .py по алфавиту
        candidates.sort(key=lambda f: f.name)
        target = candidates[0]
    
    # Запускаем
    try:
        if target.suffix == ".py":
            cmd = [str(home_dir / "venv" / "Scripts" / "python.exe"), str(target)]
        else:  # .bat
            cmd = ["cmd", "/c", str(target)]
        
        creation_flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        subprocess.Popen(cmd, cwd=str(home_dir), creationflags=creation_flags)
        return f"✅ Нашла и запустила: {target.name}. Окно открылось. Подожди 10-15 секунд и скажи 'проверь уши'."
    except Exception as e:
        return f"❌ Ошибка запуска {target.name}: {e}"
