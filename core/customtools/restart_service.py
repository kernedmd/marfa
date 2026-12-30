# -*- coding: utf-8 -*-
"""Инструмент дома «restart_service»: автономный перезапуск служб."""

TOOL_NAME = "restart_service"
TOOL_ABOUT = "Перезапускает указанную службу дома (brain, eyes, panel, ears, coder) по команде из start_marfa.json"

def run(args: dict) -> str:
    service = args.get("service", "").lower().strip()
    if not service:
        return "❌ Укажи службу в аргументах, например: {'service': 'ears'}"
    
    if service not in ["brain", "eyes", "panel", "ears", "coder"]:
        return f"❌ Неизвестная служба: {service}. Доступны: brain, eyes, panel, ears"

    if service == "coder":
        import sys as _sys
        if r"C:\Marfa" not in _sys.path:
            _sys.path.insert(0, r"C:\Marfa")
        from core import repair
        ok, msg = repair.ensure_server()
        return ("OK: " if ok else "FAIL: ") + msg

    try:
        from core import doctor
        return doctor.heal_service(service)
    except Exception as e:
        return f"❌ Ошибка при перезапуске: {e}"
