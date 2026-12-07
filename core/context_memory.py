# -*- coding: utf-8 -*-
"""core/context_memory.py — Модуль хранения контекста (Память Дома).
Утверждён Создателем 08.12.2026. Версия v2.
"""
import json
from datetime import datetime
from pathlib import Path

BASE_DIR = Path("data/context")


def save_context(session: str, dialogue_summary: str, turns_count: int = 0) -> str:
    try:
        BASE_DIR.mkdir(parents=True, exist_ok=True)
        file_path = BASE_DIR / f"{session}.json"

        old_data = {"summary": "", "updated": "", "turns_count": 0}
        if file_path.exists():
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    old_data = json.load(f)
            except json.JSONDecodeError:
                pass

        old_data["summary"] = dialogue_summary
        old_data["updated"] = datetime.now().isoformat()
        old_data["turns_count"] = turns_count if turns_count > 0 else old_data["turns_count"] + 1

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(old_data, f, ensure_ascii=False, indent=4)

        return f"Успех: контекст для сессии {session} обновлён."
    except (PermissionError, OSError) as e:
        return f"Ошибка сохранения контекста: {e}"


def load_context(session: str) -> dict:
    file_path = BASE_DIR / f"{session}.json"
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {"summary": "", "updated": "", "turns_count": 0}