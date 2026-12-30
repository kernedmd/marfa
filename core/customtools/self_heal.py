import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

# -*- coding: utf-8 -*-
"""Инструмент дома «self_heal»: автономная диагностика."""

TOOL_NAME = "self_heal"
TOOL_ABOUT = "Автоматическая проверка состояния основных органов дома и выдача плана починки"

def run(args: dict) -> str:
    """Запускает самодиагностику и выдаёт отчёт с инструкциями."""
    try:
        from core import doctor
        
        report = doctor.check_all()
        lines = ["🔍 АВТОНОМНАЯ ДИАГНОСТИКА ДОМА:", ""]
        
        checks = report.get("checks", {})
        issues_found = False
        
        # Уши
        ears = checks.get("ears", {})
        if not ears.get("ok", True):
            issues_found = True
            lines.append("👂 Уши: " + ears.get("note", "сбой") + ".")
            lines.append("   💡 Решение: Запусти файл `85_fix_ears.bat` в папке C:\Marfa")
        else:
            lines.append("👂 Уши: " + ears.get("note", "работают штатно") + ".")
            
        # Глаза
        eyes = checks.get("eyes", {})
        if not eyes.get("ok", True):
            issues_found = True
            lines.append("👁️ Глаза: " + eyes.get("note", "сбой") + ".")
            lines.append("   💡 Решение: Убедись, что запущен `llama-server.exe` для глаз (порт 8083).")
        else:
            lines.append("👁️ Глаза: " + eyes.get("note", "работают штатно") + ".")
            
        # Мозг
        brain = checks.get("brain", {})
        if not brain.get("ok", True):
            issues_found = True
            lines.append("🧠 Мозг: " + brain.get("note", "сбой") + ".")
        else:
            lines.append("🧠 Мозг: " + brain.get("note", "работает штатно") + ".")
            
        # Модели
        for model in ["model_Q4_K_M", "model_Q6_K"]:
            m = checks.get(model, {})
            if not m.get("ok", True):
                issues_found = True
                lines.append(f"📦 {model}: " + m.get("note", "отсутствует") + ".")
                
        lines.append("")
        if not issues_found:
            lines.append("✅ Все системы работают штатно. Починка не требуется.")
        else:
            lines.append("⚠️ Примечание: Из-за правил безопасности (страж customtools) я не могу")
            lines.append("самостоятельно выполнять системные команды перезапуска (subprocess запрещён).")
            lines.append("Но я проанализировала дом и точно указала выше, что нужно сделать.")
            
        return "\n".join(lines)
        
    except Exception as e:
        return f"❌ Ошибка при самодиагностике: {e}"
