# -*- coding: utf-8 -*-
"""core/path_resolver.py — резолвер путей для read_file/write_file.
Фишка 1: кэш найденных путей (ttl 30 сек) — os.walk не гоняется каждый раз.
"""
import os
import time
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent

# Кэш: имя -> (путь, timestamp)
_cache: dict[str, tuple[str, float]] = {}
_CACHE_TTL = 30  # секунд


def resolve(name: str, mode: str = "read") -> str:
    """Вернуть относительный путь. Голое имя ищет os.walk."""
    name = str(name).replace("\\", "/").strip()
    if name.startswith("./"):
        name = name[2:]
    
    # Путь с подпапкой — вернуть как есть
    if "/" in name:
        if mode == "write":
            top = name.split("/", 1)[0].lower()
            if top not in ("customtools", "data", "journal"):
                raise PermissionError(f"запись только в customtools/, data/, journal/: {name}")
        return name
    
    # Голое имя — поиск по дому
    if mode == "write":
        raise PermissionError(f"запись требует подпапку: {name}")
    
    # Кэш: проверяем
    cache_key = name.lower()
    if cache_key in _cache:
        cached_path, ts = _cache[cache_key]
        if time.time() - ts < _CACHE_TTL:
            return cached_path
    
    hits = []
    skip = {".git", "__pycache__", "venv", ".venv", "models", "node_modules"}
    for dp, dirs, files in os.walk(BASE_DIR):
        dirs[:] = [d for d in dirs if d not in skip]
        for f in files:
            if f.lower() == name.lower():
                hits.append(os.path.relpath(os.path.join(dp, f), BASE_DIR).replace("\\", "/"))
    
    if not hits:
        raise FileNotFoundError(f"{name}: не найден в доме")
    if len(hits) > 1:
        raise ValueError(f"несколько: {', '.join(sorted(hits))} — уточни путь")
    
    result = hits[0]
    _cache[cache_key] = (result, time.time())
    return result


def clear_cache() -> None:
    """Очистить кэш (для тестов или после изменений в доме)."""
    _cache.clear()


if __name__ == "__main__":
    print("agent.py ->", resolve("agent.py"))
    print("camera.py ->", resolve("camera.py"))
    try:
        resolve("x.py", mode="write")
    except PermissionError as e:
        print("write root denied:", e)
    try:
        resolve("nope.py")
    except FileNotFoundError as e:
        print("not found:", e)