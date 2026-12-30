# -*- coding: utf-8 -*-
"""КРУГ 59, шаг 4: мост из selfbuild_queue.json в конвейер автоправки.
Контур берёт дела из weak_spots.json, а находки тика пишутся в очередь —
связываем. Бэкап selfbuild.py.bak13, проверка ast.parse."""
import ast
from pathlib import Path

p = Path(r"C:\Marfa\core\selfbuild.py")
s = p.read_text(encoding="utf-8")
orig = s

A1 = """        дело = claim_top_weak_spot(data_dir)
        if дело is None:
            log_event("самоправка", detail="очередь дел пуста",
                      result="дел нет", logs_dir=logs_dir)"""
R1 = """        дело = claim_top_weak_spot(data_dir)
        if дело is None:
            дело = _claim_top_queue(data_dir)
        if дело is None:
            log_event("самоправка", detail="очередь дел пуста",
                      result="дел нет", logs_dir=logs_dir)"""

A2 = """                        if _успех:
                            close_weak_spot(дело.get("id"), "починено",
                                            data_dir=data_dir)"""
R2 = """                        if _успех:
                            if дело.get("_источник") == "очередь":
                                _close_queue_item(дело.get("id"),
                                                  data_dir=data_dir)
                            else:
                                close_weak_spot(дело.get("id"), "починено",
                                                data_dir=data_dir)"""

HELPERS = """def _claim_top_queue(data_dir=None):
    'КРУГ 59: мост очередь -> работа: верхнее открытое .py-дело очереди.'
    try:
        п = _queue_file(data_dir)
        if not п.exists():
            return None
        items = json.loads(п.read_text(encoding="utf-8-sig"))
        if not isinstance(items, list):
            return None
        for x in items:
            if not isinstance(x, dict) or x.get("статус") != "открыто":
                continue
            находка = str(x.get("находка") or "")
            цель = находка.split(":")[0].strip().replace("\\", "/")
            if цель.endswith(".py") and "/" in цель:
                дело = dict(x)
                дело["_источник"] = "очередь"
                return дело
    except Exception:
        return None
    return None


def _close_queue_item(item_id, status="сделано", data_dir=None):
    'КРУГ 59: закрыть дело очереди после успешного внедрения.'
    try:
        п = _queue_file(data_dir)
        if not п.exists():
            return False
        items = json.loads(п.read_text(encoding="utf-8-sig"))
        if not isinstance(items, list):
            return False
        for x in items:
            if isinstance(x, dict) and x.get("id") == item_id:
                x["статус"] = status
                x["закрыто"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                tmp = п.with_suffix(".tmp")
                tmp.write_text(
                    json.dumps(items, ensure_ascii=False, indent=1),
                    encoding="utf-8")
                os.replace(tmp, п)
                return True
    except Exception:
        return False
    return False
"""

changed = False
if R1 in s:
    print("OK: мост уже в tick_work")
elif A1 in s:
    s = s.replace(A1, R1, 1)
    changed = True
    print("OK: tick_work — мост подключён")
else:
    print("!! tick_work: шаблон ветки автоправки не найден")

if R2 in s:
    print("OK: закрытие очереди уже в tick_work")
elif A2 in s:
    s = s.replace(A2, R2, 1)
    changed = True
    print("OK: tick_work — закрытие очереди подключено")
else:
    print("!! tick_work: шаблон close_weak_spot не найден")

if "def _claim_top_queue" not in s:
    i = s.index("def tick_work(")
    s = s[:i] + HELPERS.strip() + "\n\n\n" + s[i:]
    changed = True
    print("OK: хелперы _claim_top_queue/_close_queue_item добавлены")
else:
    print("OK: хелперы уже на месте")

if s != orig:
    ast.parse(s)
    p.with_suffix(".py.bak13").write_text(orig, encoding="utf-8")
    p.write_text(s, encoding="utf-8")
    print("selfbuild.py записан, бэкап selfbuild.py.bak13")
else:
    print("selfbuild.py без изменений")
print("DONE")
