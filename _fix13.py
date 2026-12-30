# -*- coding: utf-8 -*-
from pathlib import Path
import ast

p = Path(r"C:\Marfa\core\selfbuild.py")
s = p.read_text(encoding="utf-8")
orig = s

anchor = ('    register_work(now, data_dir)\n'
          '    return "%s: находок %d, уроков %d" % (аспект, len(находки), уроков)')

block = '''    # КРУГ 59/продолжение: автоправка — одно настоящее дело за тик.
    # Верхнее открытое дело с явным .py -> полный конвейер ремонта:
    # make_patch -> self_apply (бэкап, старт-проверка, тесты,
    # автоОткат — броня живёт в самом конвейере). Без резолюции
    # самовнедрения — честный журнал: ждёт Создателя.
    if st.get("автоправка"):
        from core import repair as _repair
        дело = claim_top_weak_spot(data_dir)
        if дело is None:
            log_event("самоправка", detail="очередь дел пуста",
                      result="дел нет", logs_dir=logs_dir)
        else:
            находка = str(дело.get("находка") or "")
            цель = находка.split(":")[0].strip().replace("\\\\", "/")
            if not цель.endswith(".py") or "/" not in цель:
                log_event("самоправка",
                          detail="нет явного файла: " + находка[:120],
                          result="пропуск", logs_dir=logs_dir)
            else:
                _ok, _why = begin_cycle("автоправка: " + находка[:60], цель,
                                        now=now, data_dir=data_dir,
                                        logs_dir=logs_dir)
                if not _ok:
                    log_event("самоправка", goal=цель,
                              detail="контур отказал: " + str(_why),
                              result="пропуск", logs_dir=logs_dir)
                elif _repair.self_write_resolution() is None:
                    log_event("самоправка", goal=цель,
                              detail="нет резолюции самовнедрения",
                              result="ждёт Создателя", logs_dir=logs_dir)
                else:
                    _rep = _repair.make_patch(цель, находка)
                    _число = ""
                    _i = _rep.find("патч №")
                    if _i >= 0:
                        for _ch in _rep[_i + 6:]:
                            if _ch.isdigit():
                                _число += _ch
                            elif _число:
                                break
                    if not _число:
                        log_event("самоправка", goal=цель,
                                  detail="патч не вышел: " + _rep[:200],
                                  result="брак", logs_dir=logs_dir)
                    else:
                        _итог = _repair.self_apply(int(_число))
                        _успех = "ВНЕДРЁН" in _итог
                        log_event("самоправка", goal=цель,
                                  detail=_rep[:200], result=_итог[:200],
                                  logs_dir=logs_dir)
                        diary_line(("автоправка: " + цель + " — сделано")
                                   if _успех else
                                   ("автоправка не взлетела: " + цель +
                                    " — " + _rep[:100]),
                                   now, data_dir)
                        if _успех:
                            close_weak_spot(дело.get("id"), "починено",
                                            data_dir=data_dir)
'''

if "КРУГ 59/продолжение" in s:
    print("OK: автоправка уже вживлена")
elif anchor in s:
    s = s.replace(anchor, block + anchor, 1)
    ast.parse(s)
    p.with_suffix(".py.bak13").write_text(orig, encoding="utf-8")
    p.write_text(s, encoding="utf-8")
    print("OK: автоправка вживлена, бэкап selfbuild.py.bak13")
else:
    print("!! якорь не найден — пришли getsource(tick_work) ещё раз")

print("DONE")
