# -*- coding: utf-8 -*-
from pathlib import Path

p = Path(r"web\app.py")
s = p.read_text(encoding="utf-8")
i = s.index("def _k68_accountant(history):")
j = s.index("# ==== конец бухгалтера круга 68 ====", i)

new = '''def _k68_accountant(history):
    """БУХГАЛТЕР КОНТЕКСТА (круг 68): режет историю до бюджета, жирные ходы обрезает."""
    try:
        лимит = 2400
        жирный = 1500

        def _дл(м):
            return len(str(м.get("content", ""))) if isinstance(м, dict) else 0

        syst = []
        ходы = []
        for м in history:
            if not isinstance(м, dict) or м.get("role") == "system":
                syst.append(м)
            else:
                c = str(м.get("content", ""))
                if len(c) > жирный:
                    м = dict(м)
                    м["content"] = c[:жирный // 2] + "\\n…[обрезано]…\\n" + c[-жирный // 2:]
                ходы.append(м)
        общий = sum(_дл(м) for м in ходы)
        снято = 0
        while ходы and общий > лимит:
            общий -= _дл(ходы.pop(0))
            снято += 1
        try:
            with open(Path(__file__).resolve().parent.parent / "logs" / "k68_accountant.log", "a", encoding="utf-8") as к:
                к.write(time.strftime("%Y-%m-%d %H:%M:%S") + " бухгалтер: срезано ходов=" + str(снято) + " осталось=" + str(len(ходы)) + "\\n")
        except Exception:
            pass
        return syst + ходы
    except Exception:
        return history
'''
p.write_text(s[:i] + new + s[j:], encoding="utf-8")
print("OK: accountant заменён")