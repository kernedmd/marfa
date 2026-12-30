# -*- coding: utf-8 -*-
"""Инструмент дома «find_ears_script»: находит скрипт запуска ушей."""

TOOL_NAME = "find_ears_script"
TOOL_ABOUT = "Сканирует папку scripts/ и находит все файлы, связанные с ушами (ears, уши, voice, listen, микрофон). Возвращает список кандидатов."

def run(args: dict) -> str:
    import os
    from pathlib import Path
    
    scripts_dir = Path(r"C:\Marfa\scripts")
    if not scripts_dir.exists():
        return "❌ Папка scripts/ не найдена"
    
    keywords = ["ears", "уши", "voice", "listen", "micro", "слуш", "микро"]
    candidates = []
    
    for f in scripts_dir.iterdir():
        if f.is_file() and f.suffix in [".py", ".bat"]:
            name_lower = f.name.lower()
            if any(kw in name_lower for kw in keywords):
                # Читаем первые 20 строк для описания
                try:
                    with open(f, "r", encoding="utf-8", errors="replace") as fh:
                        head = "".join(fh.readlines()[:20])
                except Exception:
                    head = "(не удалось прочитать)"
                candidates.append({
                    "file": f.name,
                    "size": f.stat().st_size,
                    "head": head[:500]
                })
    
    if not candidates:
        return "⚠️ В scripts/ не найдено файлов, связанных с ушами. Показываю все файлы:" + "\n" + "\n".join([f"  - {f.name} ({f.stat().st_size} байт)" for f in scripts_dir.iterdir() if f.is_file()])
    
    lines = [f"🔍 НАЙДЕНО {len(candidates)} кандидат(ов) в scripts/:\n"]
    for c in candidates:
        lines.append(f"📄 {c['file']} ({c['size']} байт)")
        lines.append(f"   Первые строки:\n{c['head']}\n")
    
    return "\n".join(lines)
