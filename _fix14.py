# -*- coding: utf-8 -*-
from pathlib import Path
import ast

отчёт = []

def патч(путь, якорь, вставка, метка, один=True):
    п = Path(путь)
    s = п.read_text(encoding="utf-8")
    if вставка.strip() in s:
        отчёт.append(метка + ": уже вживлено")
        return
    if s.count(якорь) != 1:
        отчёт.append("%s: ЯКОРЬ неуникален (%d) — пропускаю"
                     % (метка, s.count(якорь)))
        return
    s2 = s.replace(якорь, вставка, 1)
    ast.parse(s2)
    п.with_name(п.name + ".bak14").write_text(s, encoding="utf-8")
    п.write_text(s2, encoding="utf-8")
    отчёт.append(метка + ": вживлено, бэкап .bak14")

# 1) FakeAgent — синхронизация с договором круга 58 (reply_to)
патч(r"C:\Marfa\tests\test_dialog.py",
     "def handle(self, text, history=None):",
     "def handle(self, text, history=None, reply_to=None):",
     "FakeAgent")

# 2) agent.LAST — модульная память последнего хода (круг 58, достройка)
патч(r"C:\Marfa\core\agent.py",
     '        self._turn_text = str(user_text or "")',
     '        self._turn_text = str(user_text or "")\n'
     '        # КРУГ 58 (достройка): модульная память последнего хода —\n'
     '        # панель и тесты-оракулы читают, на что отвечал дом\n'
     '        globals()["LAST"] = {"reply_to": reply_to,\n'
     '                             "текст": self._turn_text}',
     "agent.LAST")

# 3) песочница: тестам не достаётся живой мозг и живая панель
патч(r"C:\Marfa\tests\conftest.py",
     "        monkeypatch.setattr(config, _name, tmp_path / _rel)",
     '        monkeypatch.setattr(config, _name, tmp_path / _rel)\n'
     '\n'
     '    # ТРИАЖ 27.12: изоляция от живого мозга и живой панели.\n'
     '    # 1) BRAIN_URL — мёртвый порт: probe/мозг отказываются мгновенно,\n'
     '    #    «истина /props» в тестах и 100-с висяки socket.py уходят.\n'
     '    # 2) DIALOGS панели создан на импорте от реального дома —\n'
     '    #    пересадка в песочницу (закон песочницы круга 50).\n'
     '    monkeypatch.setattr(config, "BRAIN_URL", "http://127.0.0.1:9")\n'
     '    try:\n'
     '        monkeypatch.setattr(config, "PORT_BRAIN", 9)\n'
     '    except Exception:\n'
     '        pass\n'
     '    try:\n'
     '        import web.app as _webapp\n'
     '        from core.dialog import DialogStore as _DS\n'
     '        monkeypatch.setattr(_webapp, "DIALOGS",\n'
     '                            _DS(str(data / "dialog")))\n'
     '    except Exception:\n'
     '        pass',
     "conftest-изоляция")

for x in отчёт:
    print(x)
print("DONE")
