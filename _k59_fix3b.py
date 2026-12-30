# -*- coding: utf-8 -*-
"""КРУГ 59: мост очередь -> конвейер в selfbuild.py (v2, построчные вставки).

Урок v1: вставочный код не должен содержать обратных слэшей —
они сворачиваются в строковых литералах. Разделитель пути здесь
проверяется через chr(92).
"""
import ast
import shutil
from pathlib import Path

П = Path(r"C:\Marfa\core\selfbuild.py")

ХЕЛПЕРЫ = """

def _claim_top_queue(data_dir=None):
    'КРУГ 59: первое открытое дело очереди с явным .py-файлом.'
    try:
        записи = json.loads(_queue_file(data_dir).read_text(
            encoding="utf-8-sig"))
    except Exception:
        return None
    for з in записи:
        if з.get("статус") != "открыто":
            continue
        цель = str(з.get("находка", "")).split(":")[0].strip()
        if цель.endswith(".py") and ("/" in цель or chr(92) in цель):
            return з
    return None


def _close_queue_item(data_dir=None, находка=""):
    'КРУГ 59: закрыть запись очереди по тексту находки (после успеха).'
    п = _queue_file(data_dir)
    try:
        записи = json.loads(п.read_text(encoding="utf-8-sig"))
    except Exception:
        return
    изменилось = False
    for з in записи:
        if (з.get("статус") == "открыто"
                and str(з.get("находка", "")).strip() == str(находка).strip()):
            з["статус"] = "сделано"
            изменилось = True
            break
    if изменилось:
        п.write_text(json.dumps(записи, ensure_ascii=False, indent=1),
                     encoding="utf-8")
"""

ТЕСТ_ТЕКСТ = """# -*- coding: utf-8 -*-
'КРУГ 59: рабочий контур автоправки — очередь переезжает в конвейер.'
import json
from datetime import datetime
from pathlib import Path

import core.selfbuild as sb


def _свежая_песочница(tmp_path):
    data = tmp_path / "data"
    logs = tmp_path / "logs"
    data.mkdir()
    logs.mkdir()
    return data, logs


def test_queue_finding_becomes_real_edit(tmp_path, monkeypatch):
    data, logs = _свежая_песочница(tmp_path)
    номер = sb._queue_add("scripts/k59_demo.py: добавить функцию привет", data)
    assert номер is not None
    monkeypatch.setattr(sb, "_аспект_дело", lambda *a, **k: [])
    monkeypatch.setattr(sb, "veto", lambda п: (False, ""))
    monkeypatch.setattr(sb, "begin_cycle", lambda *a, **k: (True, "ок"))
    monkeypatch.setattr(sb, "close_weak_spot", lambda *a, **k: None)
    monkeypatch.setattr("core.repair.self_write_resolution",
                        lambda: {"enabled": True})
    monkeypatch.setattr("core.repair.make_patch",
                        lambda цель, треб: "патч №42 ГОТОВ: песочница")
    monkeypatch.setattr("core.repair.self_apply",
                        lambda n: "патч №%d ВНЕДРЁН мною" % n)
    итог = sb.tick_work(datetime(2026, 12, 28, 12, 0), data_dir=data,
                        logs_dir=logs)
    assert isinstance(итог, str), итог
    items = json.loads(sb._queue_file(data).read_text(encoding="utf-8-sig"))
    assert items[0]["статус"] == "сделано", items[0]
    журнал = (Path(logs) / "selfbuild.jsonl").read_text(encoding="utf-8")
    assert "ВНЕДРЁН" in журнал, журнал[-400:]


def test_red_patch_does_not_close_case(tmp_path, monkeypatch):
    data, logs = _свежая_песочница(tmp_path)
    sb._queue_add("scripts/k59_demo2.py: добавить функцию прощай", data)
    monkeypatch.setattr(sb, "_аспект_дело", lambda *a, **k: [])
    monkeypatch.setattr(sb, "veto", lambda п: (False, ""))
    monkeypatch.setattr(sb, "begin_cycle", lambda *a, **k: (True, "ок"))
    monkeypatch.setattr("core.repair.self_write_resolution",
                        lambda: {"enabled": True})
    monkeypatch.setattr("core.repair.make_patch",
                        lambda цель, треб: "патч №43 ГОТОВ: x")
    monkeypatch.setattr("core.repair.self_apply",
                        lambda n: "патч №%d не внедряется: старт красный" % n)
    sb.tick_work(datetime(2026, 12, 28, 12, 0), data_dir=data, logs_dir=logs)
    items = json.loads(sb._queue_file(data).read_text(encoding="utf-8-sig"))
    assert items[0]["статус"] == "открыто", items[0]
    журнал = (Path(logs) / "selfbuild.jsonl").read_text(encoding="utf-8")
    assert "не внедряется" in журнал, журнал[-400:]
"""

s = П.read_text(encoding="utf-8-sig")
строки = s.split("\n")
дел = 0

if "def _claim_top_queue" not in s:
    строки.extend(["", ""] + ХЕЛПЕРЫ.strip("\n").split("\n"))
    дел += 1
    print("OK: хелперы добавлены")
else:
    print("OK: хелперы уже на месте")

if "дело = _claim_top_queue(data_dir)" not in s:
    иж = None
    for k, т in enumerate(строки):
        if т.strip() == "дело = claim_top_weak_spot(data_dir)":
            иж = k
            break
    if иж is None or строки[иж + 1].strip() != "if дело is None:":
        print("!! мост: место не найдено — пришли selfbuild.py:775-800")
    else:
        отст = " " * (len(строки[иж + 1]) - len(строки[иж + 1].lstrip()))
        строки.insert(иж + 2, отст + "    дело = _claim_top_queue(data_dir)")
        дел += 1
        print("OK: мост подключён")
else:
    print("OK: мост уже подключён")

ик = None
for k, т in enumerate(строки):
    if 'close_weak_spot(дело.get("id")' in т:
        ик = k
        break
if "_close_queue_item(data_dir, находка)" not in s:
    if ик is None or ик < 1 or строки[ик - 1].strip() != "if _успех:":
        print("!! закрытие: место не найдено — пришли selfbuild.py:820-835")
    else:
        отст = " " * (len(строки[ик]) - len(строки[ик].lstrip()))
        строки.insert(ик + 2, отст + "_close_queue_item(data_dir, находка)")
        дел += 1
        print("OK: закрытие очереди подключено")
else:
    print("OK: закрытие уже подключено")

if дел:
    s2 = "\n".join(строки)
    ast.parse(s2)
    shutil.copyfile(str(П), str(П.with_suffix(".py.bak13")))
    П.write_text(s2, encoding="utf-8")
    ast.parse(П.read_text(encoding="utf-8-sig"))
    print("OK: selfbuild.py записан, бэкап .bak13, повторная проверка пройдена")
else:
    print("OK: правки не требовались")

ТЕСТ = Path(r"C:\Marfa\tests\test_k59_selfbuild_cycle.py")
ТЕСТ.write_text(ТЕСТ_ТЕКСТ, encoding="utf-8")
print("OK: тест-файл обновлён (конвейер под фейками)")
print("DONE")
