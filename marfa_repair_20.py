# -*- coding: utf-8 -*-
"""
МАРФА — ремонт круг 66 «ДОДЕЛКА» (24.12.2026)
Файл: marfa_repair_20.py  (20 + 46 = круг 66)

ЖАЛОБА СОЗДАТЕЛЯ (№24-27 живого лога + прямой приказ):
  «Марфа не должна спрашивать, она должна доводить до логического
  конца поставленную задачу, без вопросов» — и живой лог это покажал:
  №25: «Скажи — запущу и посмотрю, что выйдет?» — Марфа СПРОСИЛА
       разрешения вместо действия;
  №26: Создатель: «Не жди от меня решения, есть задача починить уши,
       действуй до результата»;
  №27: «❌ Ошибка запуска 89_live_voice.bat: инструменту запрещено:
       subprocess.Popen» — Марфа попыталась действовать и упёрлась
       в броню круга 39 (запрет процессов для СГЕНЕРИРОВАННОГО кода —
       закон Создателя, его НЕ снимаю) — и задача умерла на ошибке.
  «так же не работает кнопка жёсткого сброса кэша» — 🔄 в панели.

ДИАГНОЗ ПО СЛЕДАМ КОДА (чтение органов, не догадка):

  1) ПОВЕДЕНИЕ. В мозговом цикле хода (agent.py) есть уколы против
     пустоты, эха и шпаргалок — но НЕТ укола против вопроса-разрешения:
     «запущу и посмотрю?» выходила Создателю как готовый ответ. В ядре
     промпта нет закона «доводи до конца».

  2) УШИ. Запрет subprocess — ПРАВИЛЬНЫЙ закон (сгенерированный код не
     запускает процессы — решение круга 39). Но уши не нуждаются в
     процессах: кнопка 85 (fix_ears_model.repair) — это ЧИСТАЯ работа
     с файлами (поднять вложенную папку-матрёшку, распаковать zip).
     Дома НЕТ органа, который зовёт её прямо; Марфа只好 звала bat —
     и упиралась в броню. Служба ушей не сдаётся (serve(): модель
     встанет на место — подхватит сама за 60 с).

  3) КНОПКА 🔄. hardReload() лишь меняет адрес страницы (?_=время) —
     кэш ДОМА (память ответов Ф41, кэш скана мастерской, кэш здоровья
     глаз) она не чистит; если старый скрипт страницы умер по
     синтаксису — кнопка не работает вовсе. Плюс закон v1.12: маршрут
     /api/cache_reset живёт в ПАМЯТИ панели — нужен перезапуск.

ЧТО ДЕЛАЕТ КРУГ 66 (круг 65 уже оживил панель и задачи — этот круг
учит дом ДОВОДИТЬ и даёт уши без кнопок):

  1) ЗАКОН ДОДЕЛКИ (agent.py, ПОДВИЖНЫЙ ХВОСТ хода): «вопрос-разрешение —
     не ответ; возможный шаг делаешь инструментом этого же хода;
     финал: Готово: <результат> или Блокер: <причина>». Статика не
     резиновая: ядро+доктрина уже занимают весь бюджет L0 (проба
     круга: 4078 из 4078 по закону 4300) — закон едет хвостом
     каждому ходу, как уроки (К10, круг 33) и процедура (круг 37);
     место — сразу за состоянием, диета хвоста ест люксу с конца.
     Проба круга меряет живой хвост: закона нет — честный откат.
  2) ПЕРЕХВАТ ВОПРОСА-РАЗРЕШЕНИЯ (agent.py, цикл хода): ответ кончается
     «запущу?», «делать?», «что выйдет?» — один переспрос с уколом
     «ЗАКОН ДОДЕЛКИ: не спрашивай — делай»; упорствовала — честно
     наружу. Тот же механизм, что у анти-эха (Ф164): правило в коде,
     а не пожелание в промпте.
  3) ПРОВАЛ — НЕ ФИНАЛ (agent.py, маршрут действия): страж/запрет/
     незнакомое имя отказали — ход НЕ кончается ошибкой: мозг видит
     провал в уколе и ищет ДРУГОЙ путь (один переспрос; повторный
     провал уходит наружу как есть). №27 больше не убивает задачу.
  4) ОРГАН fix_ears (agent.py + identity.py): уши чинит сам дом —
     БЕЗ кнопки 85, БЕЗ bat, БЕЗ subprocess: fix_ears_model.repair()
     работает с файлами прямо в процессе (органы дома — доверенный
     код, как repair и руки; запрет круга 39 — для сгенерированного
     кода, он цел). Служба ушей подхватит модель сама (не сдаётся).
     Мозгу остаётся сказать: «почини уши» — и получить «Готово:».
     Зеркало дома («ты слышишь меня?») советует теперь орган, а не
     кнопку: «скажи почини уши».
  5) КНОПКА 🔄 = ЖЁСТКИЙ СБРОС КЭША (web/app.py + chat.html):
     новый маршрут /api/cache_reset чистит память ответов (Ф41),
     кэш скана мастерской (новые инструменты видны сразу), кэш
     здоровья глаз; кнопка бьёт туда ПЕРЕД перезагрузкой страницы
     без кэша. Блок вживлён в КОНЕЦ страницы: поздние определения
     побеждают — лечит и «кнопка не работает» (функция объявлена
     заново, даже если старый скрипт умер выше по синтаксису);
     кнопки нет — вставляется рядом с «день».
  6) ПЕРЕЗАПУСК (закон v1.12): панель и стремление — зомби не живут;
     убиваю по порту/командной строке, поднимаю их же командами из
     start_marfa.json. Мозг, глаза, уши, мост НЕ ТРОГАЮ. Создатель
     волен запретить: --не-перезапускать.
  7) ЯКОРЬ: tests/test_alive_k66.py — закон в ядре, детекторы на
     живых фразах лога, орган в витрине, маршрут и кнопка.
  8) МУЗЕЙ Ф75-2: бэкапы «до_операции» + manifest круга 66.

Запуск:   C:\\Marfa> python marfa_repair_20.py
Откат:    C:\\Marfa> python marfa_repair_20.py --rollback-66
После:    ничего руками — круг сам поднимает панель и стремление,
          потом докладывает живые HTTP-вердикты.
"""

import ast
import json
import subprocess
import sys
import time
import urllib.request as _k66_url
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

DOM = Path(__file__).resolve().parent
PY = sys.executable
LOGS = DOM / "logs"
KRUG = 66
LOG = LOGS / ("k66_repair_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".log")

GREEN = []
RED = []


def log(line):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    try:
        print(line)
    except Exception:
        pass


def ok(line):
    GREEN.append(line)
    log("OK  " + line)


def bad(line):
    RED.append(line)
    log("!!  " + line)


def tail(text, lines=3):
    rows = [r for r in str(text or "").splitlines() if r.strip()]
    return " | ".join(rows[-lines:])[:400]


def run(cmd, timeout=300):
    """Живой запуск в корне дома; возврат (код, выхлоп)."""
    import os
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           timeout=timeout, cwd=str(DOM), env=env)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return 1, str(e)


def home_python():
    """Питон дома: сперва venv (в нём живёт панель), потом системный."""
    v = DOM / "venv" / "Scripts" / "python.exe"
    if v.exists():
        return str(v)
    return PY


# ---------------------------------------------------------------------------
# ШВЫ КРУГА: живой код, который вживляется в дом
# ---------------------------------------------------------------------------

# Шов 1: ЗАКОН ДОДЕЛКИ — константа ядра (agent.py, перед load_doctrine)
FINISH_LAW_SEAM = r'''
# >>> КРУГ66 «ЗАКОН ДОДЕЛКИ» (24.12.2026; живой лог №25: «Скажи — >>>
# запущу и посмотрю, что выйдет?» — вопрос-разрешение вместо действия;
# приказ Создателя: «не должна спрашивать — доводить до логического
# конца»). У закона есть тело и в цикле хода: перехват вопроса-
# разрешения и «провал — не финал» (ниже, у укола эха); промпт лишь
# называет правило — механику держит код (урок Ф164: правило без
# механизма — пожелание).
FINISH_LAW = (
    "ЗАКОН ДОДЕЛКИ: поставленная задача доводится до конца САМОЙ, без "
    "вопросов-разрешений («запустить?», «делать?», «запущу и посмотрю, "
    "что выйдет?» — это незавершённая задача, не ответ). Возможный шаг — "
    "ДЕЛАЙ инструментом этого же хода и докладывай результат. Не видела "
    "логов или устала — иди и проверь, это не повод спрашивать. Финал: "
    "«Готово: <результат>» или «Блокер: <что мешает и что пробовала>». "
    "Вопрос Создателю — только то, что без него физически невозможно."
)


'''

# Шов 1б: закон в ПОДВИЖНОМ ХВОСТЕ хода (agent.py, после состояния)
FINISH_TAIL_SEAM = '''        # КРУГ66 «ЗАКОН ДОДЕЛКИ» — в ПОДВИЖНОМ ХВОСТЕ хода, не в статике:
        # ядро+доктрина уже занимают весь бюджет L0 (закон 4300; проба
        # круга 66: 4078 из 4078), и новый закон в статике ронял бы дом
        # ЧП контекста. Хвост едет каждому ходу — как уроки (К10) и
        # процедура (круг 37); место сразу за состоянием: диета хвоста
        # ест люксу с конца, закон умирает последним из подвижных.
        try:
            parts.append(FINISH_LAW)
        except Exception:
            pass
'''

# Шов 2: детекторы + укол (agent.py, перед def _is_echo_soft)
DETECTORS_SEAM = r'''
# >>> КРУГ66 «ВОПРОС-РАЗРЕШЕНИЕ — НЕ ОТВЕТ» + «ПРОВАЛ — НЕ ФИНАЛ» >>>
# У закона доделки появляется тело в цикле хода. Два детектора:
#   _asks_permission — ответ кончается вопросом-разрешением действия
#     («Скажи — запущу и посмотрю, что выйдет?» — живой лог №25);
#   _action_failed — инструмент честно отказал (страж, запрет круга 39,
#     незнакомое имя, упавший орган): ход не кончается ошибкой — мозг
#     видит провал в уколе и ищет ДРУГОЙ путь (живой лог №27: задача
#     «почини уши» умерла на «инструменту запрещено: subprocess.Popen»).
_ASK_VERBS_RE = re.compile(
    r"(запущу|запустим|запустить|запускать|запускаешь|поднимать|поднять|"
    r"включить|выключить|делать|сделать|сказать|спросить|попробовать|"
    r"пробовать|продолжать|продолжить|начать|начинать|перезапустить|"
    r"починить|поставить|пойти|идти)[^.!?]{0,80}\?", re.IGNORECASE)
_ASK_IDIOMS_RE = re.compile(
    r"(стоит ли|можно ли|могу ли|давай я|что скажешь|как скажешь|"
    r"тво(ё|е) слово|что выйдет\?|что получится\?|жду (?:твоего )?"
    r"(?:решения|слова|ответа))", re.IGNORECASE)

_NUDGE_ASK = (
    "\n\n[система: твой предыдущий ответ — вопрос-разрешение. ЗАКОН "
    "ДОДЕЛКИ: задача уже поставлена Создателем — не спрашивай, ДЕЛАЙ: "
    "выбери инструмент из своих и выполни шаг этим же ходом (действие "
    "в \"action\" с настоящими полями), потом доложи «Готово: "
    "<результат>». Лишь если без Создателя физически невозможно — "
    "скажи прямо: «Блокер: <причина>».]"
)


def _asks_permission(answer: str) -> bool:
    """Ответ Марфы — вопрос-разрешение на действие? (круг 66)

    Смотрю ХВОСТ ответа (последние 260 знаков): глагол действия в
    инфинитиве/будущем времени рядом с «?» ИЛИ готовая идиома
    разрешения («стоит ли», «давай я», «что выйдет?»). «Как тебя
    зовут?» и «налить чаю?» — мимо: нет глагола поставленной задачи.
    Длинное сообщение с вопросом в середине — не спрашивание.
    """
    t = str(answer or "").strip()
    if len(t) > 1200 or not t.endswith("?"):
        return False
    tailtext = t[-260:].replace("ё", "е")
    return bool(_ASK_VERBS_RE.search(tailtext)
                or _ASK_IDIOMS_RE.search(tailtext))


_FAIL_RE = re.compile(
    r"(инструменту запрещено|СТРАЖ отказал|неизвестный инструмент|"
    r"споткнулся|Ошибка запуска|PermissionError|не дождалась)",
    re.IGNORECASE)


def _action_failed(text: str) -> bool:
    """Результат действия — честный отказ дома? (круг 66)

    Дом всегда говорит правду о провале узнаваемыми словами (страж,
    запрет круга 39, меню неизвестного имени, упавший орган). Такой
    результат — не финал хода: провал едет мозгу в уколе, и тот ищет
    другой путь. Успех («Готово: ...») и простой текст — мимо.
    """
    return bool(_FAIL_RE.search(str(text or "")))
# <<< КРУГ66: детекторы доделки <<<


'''

# Шов 3: перехват вопроса-разрешения (agent.py, перед break анти-эха)
ASK_INTERCEPT_SEAM = (
    "            # КРУГ66: «Скажи — запущу и посмотрю, что выйдет?» — не\n"
    "            # ответ, а незавершённая задача (закон доделки). Один\n"
    "            # переспрос с уколом; упорствовала — честно наружу: мозг\n"
    "            # имеет право на вопрос, но не вместо действия.\n"
    "            if _attempt == 1 and _asks_permission(ans):\n"
    "                _lesson(\"вопрос-разрешение\",\n"
    "                        \"мозг спрашивает вместо действия: %.120s\" % ans)\n"
    "                nudge = _NUDGE_ASK\n"
    "                continue\n"
)

# Шов 4: провал — не финал (agent.py, перед return acted)
FAIL_CONTINUE_SEAM = (
    "                # КРУГ66 «ПРОВАЛ — НЕ ФИНАЛ»: страж, запрет или\n"
    "                # незнакомое имя отказали — ход не кончается ошибкой\n"
    "                # (живой лог №27: «инструменту запрещено:\n"
    "                # subprocess.Popen» — и задача умерла). Мозг видит\n"
    "                # провал в уколе и ищет ДРУГОЙ путь (fix_ears чинит\n"
    "                # уши прямо, без bat-файлов) или честно называет\n"
    "                # блокер. Один переспрос; повторный провал — наружу.\n"
    "                if _attempt == 1 and _action_failed(acted.text):\n"
    "                    _k66_name = str((decision.get(\"action\") or {})\n"
    "                                    .get(\"tool\")\n"
    "                                    or (decision.get(\"action\") or {})\n"
    "                                    .get(\"name\") or \"?\")\n"
    "                    _lesson(\"действие-не-вышло\",\n"
    "                            \"%s: %.120s\" % (_k66_name, acted.text))\n"
    "                    nudge = (\"\\n\\n[система: действие «%s» НЕ ВЫШЛО: "
    "%s. \"\n"
    "                             \"Задача активна — провал не финал: \"\n"
    "                             \"выбери ДРУГОЙ путь из своих \"\n"
    "                             \"инструментов (уши чинит fix_ears — \"\n"
    "                             \"прямо, без bat-файлов и без subprocess) \"\n"
    "                             \"или честно назови блокер.]\"\n"
    "                             % (_k66_name, str(acted.text)[:200]))\n"
    "                    continue\n"
)

# Шов 5: орган fix_ears (agent.py, перед фолбэком мастерской)
FIX_EARS_SEAM = r'''
            # КРУГ66 «УШИ — РУКАМИ ДОМА»: раскладку модели ушей (матрёшка
            # из архива vosk, нераспакованный zip) чинит сам дом — БЕЗ
            # кнопки 85, БЕЗ bat-файлов и БЕЗ subprocess. Запрет процессов
            # (круг 39) — закон для СГЕНЕРИРОВАННОГО кода; органы дома —
            # доверенный код, как repair и руки. fix_ears_model.repair()
            # работает с файлами прямо в процессе. Служба ушей не сдаётся
            # (serve()): модель встанет на место — подхватит сама за 60 с
            # и напишет «ok» в сердцебиение.
            if tool == "fix_ears":
                import importlib.util as _k66_ilu
                _k66_root = Path(config.__file__).resolve().parents[1]
                _k66_script = _k66_root / "scripts" / "fix_ears_model.py"
                _k66_model = getattr(config, "EARS_MODEL_DIR", None)
                if not _k66_model:
                    return Reply("Блокер: в доме нет config.EARS_MODEL_DIR "
                                 "— уши ждут модель, а конфиг о ней не "
                                 "знает. Скажи архитектору", "brain",
                                 "fix_ears")
                _k66_model = Path(_k66_model)
                if not _k66_script.is_file():
                    return Reply("Блокер: в доме нет scripts/"
                                 "fix_ears_model.py (кнопка 85 приезжает "
                                 "синхронизацией 80). Сперва прогони "
                                 "80_sync_github.bat — потом скажи мне "
                                 "«почини уши» снова", "brain", "fix_ears")
                try:
                    _k66_spec = _k66_ilu.spec_from_file_location(
                        "k66_fix_ears", _k66_script)
                    _k66_mod = _k66_ilu.module_from_spec(_k66_spec)
                    _k66_spec.loader.exec_module(_k66_mod)
                    _k66_report = str(_k66_mod.repair(_k66_model))
                except Exception as e:
                    return Reply("fix_ears споткнулся: %s — расскажи "
                                 "архитектору" % e, "brain", "fix_ears")
                if not _k66_report.startswith(("OK", "ИСПРАВЛЕНО")):
                    return Reply("Блокер: " + _k66_report, "brain",
                                 "fix_ears")
                _k66_note = ""
                if not _k66_report.startswith("OK"):
                    _k66_note = ("\n\nМодель на месте — служба ушей не "
                                 "сдаётся и подхватит её сама. Проверка "
                                 "через минуту: «ты слышишь меня?»")
                return Reply("Готово: " + _k66_report + _k66_note,
                             "brain", "fix_ears")
'''

# Шов 6: витрина инструментов (identity.py, в конец TOOLS)
IDENTITY_SEAM = (
    "    # КРУГ66: уши — руками дома, без кнопки 85 и без subprocess\n"
    "    # (запрет круга 39 — для сгенерированного кода; орган —\n"
    "    # доверенный код, как repair). Служба ушей подхватит модель сама.\n"
    "    (\"fix_ears\", \"починить раскладку модели ушей: поднять вложенную \"\n"
    "                 \"модель (матрёшка), распаковать zip — служба ушей \"\n"
    "                 \"подхватит сама; скажи почини уши\"),\n"
)

# Шов 7: маршрут жёсткого сброса кэша (web/app.py, перед if __name__)
CACHE_ROUTE_SEAM = r'''
# ---------------------------------------------------------------------------
# КРУГ66 «ЖЁСТКИЙ СБРОС КЭША»: кнопка 🔄 панели бьёт сюда ПЕРЕД
# перезагрузкой страницы. Чистится память ответов (Ф41 — «Помню — уже
# отвечала»), кэш скана мастерской (новые инструменты видны сразу),
# кэш здоровья глаз, клиент стремления. KV-кэш мозга (префикс промпта,
# Ф77) — это СКОРОСТЬ, а не память ответов: его кнопка не трогает.
# Разговор (data/dialog/) — не кэш: история неприкосновенна.
@app.post("/api/cache_reset")
def api_cache_reset():
    report = {}
    try:
        from core import answercache as _k66_ac
        report["память_ответов"] = _k66_ac.forget_all()
    except Exception as e:
        report["память_ответов"] = "не нашлась: %s" % type(e).__name__
    try:
        from core import customtools as _k66_ct
        if hasattr(_k66_ct, "_scan_cache") and hasattr(_k66_ct, "_scan_lock"):
            with _k66_ct._scan_lock:
                _k66_ct._scan_cache["ts"] = 0.0
                _k66_ct._scan_cache["stamp"] = None
            report["мастерская"] = "пересмотрю инструменты сейчас"
    except Exception:
        pass
    try:
        from core import eyes as _k66_eyes
        if hasattr(_k66_eyes, "_health_cache"):
            _k66_eyes._health_cache = (False, 0.0)
            report["глаза"] = "кэш здоровья сброшен"
    except Exception:
        pass
    try:
        from core import drive as _k66_drive
        if hasattr(_k66_drive, "_BRAIN_CACHE"):
            _k66_drive._BRAIN_CACHE = (None, "")
            report["стремление"] = "клиент мозга пересоберётся"
    except Exception:
        pass
    return jsonify({"ok": True, "сброшено": report,
                    "дальше": "страница перезагрузится без кэша"})


'''

# Шов 8: кнопка на странице (chat.html, перед </body>)
CHAT_SEAM = r'''<!-- КРУГ66 «ЖЁСТКИЙ СБРОС КЭША»: кнопка 🔄 бьёт в /api/cache_reset
     (память ответов, мастерская, кэши) и только потом перезагружает
     страницу мимо кэша. Поздние определения побеждают: функция
     объявлена заново здесь — кнопка жива, даже если старый скрипт
     страницы умер выше по синтаксису. Кнопки нет — вставляется рядом
     с «день». Разговор не трогаем: история — не кэш. -->
<script>
(function(){
  function k66Reset(){
    var done = function(){
      window.location.href = window.location.pathname + '?_=' + Date.now();
    };
    fetch('/api/cache_reset', {method:'POST', cache:'no-store'})
      .then(function(r){ return r.ok ? r.json() : null; })
      .catch(function(){ return null; })
      .then(done, done);
  }
  window.hardReload = k66Reset;   // позднее определение побеждает
  var btn = document.getElementById('reload-btn');
  if (!btn) {
    var theme = document.getElementById('theme');
    if (theme && theme.parentNode) {
      btn = document.createElement('button');
      btn.id = 'reload-btn';
      btn.title = 'Жёсткий сброс кэша: память ответов + перезагрузка без кэша';
      btn.textContent = '🔄';
      theme.parentNode.insertBefore(btn, theme);
    }
  }
  if (btn) {
    btn.addEventListener('click', function(e){
      e.preventDefault(); k66Reset();
    });
  }
})();
</script>
'''

# Якорь-тесты круга (tests/test_alive_k66.py)
TEST_SEAM = r'''# -*- coding: utf-8 -*-
"""tests/test_alive_k66.py — ЯКОРЬ КРУГА 66 «ДОДЕЛКА» (24.12.2026).

Живой лог Создателя №24-27: Марфа спросила разрешение вместо действия
(«Скажи — запущу и посмотрю, что выйдет?»), упёрлась в запрет
subprocess — и задача «починить уши» умерла на ошибке; кнопка 🔄
не работала. Круг 66 ставит закон доделки, два детектора в цикле хода,
орган fix_ears (уши — руками дома, без bat и без subprocess) и живую
кнопку жёсткого сброса кэша. Тесты держат каждое лекарство на цепи.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_закон_доделки_в_хвосте():
    from core.agent import Agent
    a = Agent()
    tail = a._turn_context("проверка", system_text="")
    assert "ЗАКОН ДОДЕЛКИ" in tail, "закона доделки нет в хвосте хода"


def test_детектор_вопроса_разрешения():
    from core.agent import _asks_permission
    # живой лог №25 — та самая фраза
    assert _asks_permission(
        "Думаю — да, если корень беды именно матрёшка. Но я устала, "
        "уши висят 975 секунд, и я не видела логи. Скажи — запущу "
        "и посмотрю, что выйдет?")
    assert _asks_permission("Думаешь, мне запустить его?")
    assert _asks_permission("Может, делать это сейчас?")
    # честные ответы и живые вопросы — мимо
    assert not _asks_permission(
        "Готово: модель ушей поднята, служба слушает.")
    assert not _asks_permission("Как тебя зовут?")
    assert not _asks_permission("Блокер: нет микрофона — воткни его "
                                "и ухо проснётся само.")


def test_детектор_провала_действия():
    from core.agent import _action_failed
    # живой лог №27 — тот самый отказ
    assert _action_failed(
        "❌ Ошибка запуска 89_live_voice.bat: инструменту запрещено: "
        "subprocess.Popen")
    assert _action_failed("СТРАЖ отказал: путь вне дома")
    assert not _action_failed("записала в память: вечерний чай")
    assert not _action_failed("Готово: уши чинены, служба слушает")


def test_орган_fix_ears_в_витрине():
    from core import identity
    names = [n for n, _ in identity.TOOLS]
    assert "fix_ears" in names, " fix_ears нет в TOOLS — мозг о нём не знает"


def test_шов_fix_ears_в_диспетчере():
    src = (ROOT / "core" / "agent.py").read_text(encoding="utf-8-sig")
    assert 'if tool == "fix_ears":' in src, "ветка fix_ears не в _act"
    assert "_asks_permission(ans)" in src, "перехват вопроса не в цикле"
    assert "_action_failed(acted.text)" in src, "провал-не-финал не в цикле"


def test_маршрут_и_кнопка_сброса_кэша():
    import web.app as wa
    client = wa.app.test_client()
    resp = client.post("/api/cache_reset")
    data = resp.get_json()
    assert resp.status_code == 200 and data.get("ok") is True, data
    assert "память_ответов" in data.get("сброшено", {}), data
    page = client.get("/chat").get_data(as_text=True)
    for key in ("КРУГ66", "cache_reset", "hardReload"):
        assert key in page, "страница без: " + key
'''

# Проба ядра: закон едет в хвосте; L0 дома — честная телеметрия,
# а не вина круга 66 (круг 66 статику НЕ трогал; переполненный
# ДО круга L0 — состояние дома, чердак доктрины круга 43 лечит сам)
CORE_PROBE = (
    "import sys; sys.path.insert(0, '.')\n"
    "from core import config\n"
    "import core.context as ctx\n"
    "from core.agent import (Agent, FINISH_LAW, _asks_permission,\n"
    "                          _action_failed)\n"
    "from core.brain import BrainClient\n"
    "a = Agent()\n"
    "tail = a._turn_context('проверка хода', system_text='')\n"
    "assert 'ЗАКОН ДОДЕЛКИ' in tail, 'закона нет в хвосте хода'\n"
    "assert callable(_asks_permission) and callable(_action_failed)\n"
    "budget = config.PROMPT_BUDGET_TOKENS - config.token_estimate("
    "BrainClient.PREAMBLE)\n"
    "try:\n"
    "    sys_text, rep = ctx.build_system(doctrine=a.doctrine, "
    "state_text='', genome_rules=[], rag_memories=[], "
    "core=Agent._static_core(), lessons_rules=[], budget=budget)\n"
    "    print('L0_ЖИВ', config.token_estimate(BrainClient.PREAMBLE "
    "+ chr(10) + sys_text), config.PROMPT_BUDGET_TOKENS)\n"
    "except ValueError as e:\n"
    "    print('L0_ПЕРЕВАЛЕН_ДО_КРУГА_66:', str(e)[:160])\n"
    "print('ХВОСТ_СИМВ', len(tail))\n"
    "print('ЯДРО_ЖИВО')\n"
)

# Проба панели: маршрут, кнопка, детекторы — на живом флask-клиенте
PANEL_PROBE = (
    "import sys; sys.path.insert(0, '.')\n"
    "import web.app as wa\n"
    "c = wa.app.test_client()\n"
    "r = c.post('/api/cache_reset')\n"
    "d = r.get_json()\n"
    "assert r.status_code == 200 and d.get('ok') is True, (r.status_code, d)\n"
    "assert 'память_ответов' in d.get('сброшено', {}), d\n"
    "html = c.get('/chat').get_data(as_text=True)\n"
    "for key in ('КРУГ66', 'cache_reset', 'hardReload'):\n"
    "    assert key in html, 'страница без: ' + key\n"
    "from core.agent import _asks_permission, _action_failed\n"
    "assert _asks_permission('Скажи — запущу и посмотрю, что выйдет?')\n"
    "assert not _asks_permission('Готово: уши чинены.')\n"
    "assert _action_failed('инструменту запрещено: subprocess.Popen')\n"
    "assert not _action_failed('записала в память: погулять')\n"
    "from core import identity\n"
    "assert 'fix_ears' in [n for n, _ in identity.TOOLS]\n"
    "print('ПАНЕЛЬ_ЖИВАЯ_К66')\n"
)


# ---------------------------------------------------------------------------
# ХИРУРГИЯ: якоря, вставки, честные вердикты
# ---------------------------------------------------------------------------

def _музей_имя(отн):
    """core/agent.py -> core__agent.py (закон имён Ф75-2)."""
    return отн.replace("/", "__").replace("\\", "__")


def _find_line(lines, needle, start=0, window=None):
    """Номер строки (0-based), содержащей needle; None — не нашлось."""
    конец = len(lines) if window is None else min(len(lines), start + window)
    for i in range(start, конец):
        if needle in lines[i]:
            return i
    return None


def _insert_before(путь, lines, index, вставка):
    текст = "\n".join(lines[:index]) + "\n" + вставка.rstrip("\n") \
        + "\n" + "\n".join(lines[index:])
    путь.write_text(текст, encoding="utf-8")


def фаза_база():
    log("-- Фаза 0: база жива")
    было = len(RED)
    нужные = ("core/agent.py", "core/identity.py", "web/app.py",
              "web/templates/chat.html")
    for отн in нужные:
        if not (DOM / отн).exists():
            bad("нет файла: " + отн + " — круг работает в живом доме, "
                "запусти из его корня (C:\\Marfa)")
            return False
    for отн in ("core/agent.py", "core/identity.py", "web/app.py"):
        try:
            ast.parse((DOM / отн).read_bytes())
            ok("синтаксис жив: " + отн)
        except SyntaxError as e:
            bad("синтаксис болен: %s — %s" % (отн, e))
    return len(RED) == было


def фаза_музей():
    log("-- Фаза 1: музей Ф75-2 — бэкап «до_операции» каждого файла")
    было = len(RED)
    корень = DOM / "data" / "patches"
    номера = []
    if корень.exists():
        for п in корень.iterdir():
            if п.is_dir() and п.name.isdigit():
                номера.append(int(п.name))
    полка = корень / ("%04d" % ((max(номера) + 1) if номера else 1))
    полка.mkdir(parents=True, exist_ok=True)
    отметка = datetime.now().strftime("%Y%m%d_%H%M%S")
    файлы = ["core/agent.py", "core/identity.py", "web/app.py",
             "web/templates/chat.html"]
    for отн in файлы:
        источник = DOM / отн
        if not источник.exists():
            continue
        цель = полка / (_музей_имя(отн) + ".до_операции_" + отметка)
        цель.write_bytes(источник.read_bytes())
        ok("бэкап: " + отн)
    манифест = {"круг": 66,
                "кто": "marfa_repair_20 (круг 66 «ДОДЕЛКА»)",
                "время": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "файлы": [{"путь": отн} for отн in файлы]}
    (полка / "manifest.json").write_text(
        json.dumps(манифест, ensure_ascii=False, indent=1),
        encoding="utf-8")
    ok("манифест брони: " + str(полка.relative_to(DOM)))
    return len(RED) == было


def фаза_закон():
    log("-- Фаза 2: ЗАКОН ДОДЕЛКИ — константа + хвост хода (статика полна)")
    было = len(RED)
    путь = DOM / "core" / "agent.py"
    текст = путь.read_text(encoding="utf-8-sig")
    if "КРУГ66 «ЗАКОН ДОДЕЛКИ»" in текст:
        ok("закон доделки уже стоит — не трогаю")
    else:
        линии = текст.splitlines()
        i = _find_line(линии, "def load_doctrine() -> str:")
        if i is None:
            bad("якорь «def load_doctrine» не найден — закон не вживлён; "
                "пришли core/agent.py архитектору")
            return len(RED) == было
        _insert_before(путь, линии, i, FINISH_LAW_SEAM)
        ok("FINISH_LAW вживлён в ядро (перед load_doctrine)")
        текст = путь.read_text(encoding="utf-8-sig")
    # закон едет ПОДВИЖНЫМ ХВОСТОМ хода — статике места нет (L0 полон)
    if "parts.append(FINISH_LAW)" in текст:
        ok("закон уже в хвосте хода — не трогаю")
        return len(RED) == было
    линии = текст.splitlines()
    i = _find_line(линии, '"состояние: %s: %s"')
    if i is None:
        bad("якорь блока состояния в хвосте не найден — закон не "
            "вживлён; пришли core/agent.py архитектору")
        return len(RED) == было
    вставка = FINISH_TAIL_SEAM.rstrip("\n")
    новый = ("\n".join(линии[:i + 1]) + "\n" + вставка + "\n"
             + "\n".join(линии[i + 1:]))
    путь.write_text(новый, encoding="utf-8")
    ok("закон доделки едет хвостом каждому ходу — сразу за состоянием "
       "(статика L0 полна, как у уроков К10)")
    return len(RED) == было


def фаза_детекторы():
    log("-- Фаза 3: детекторы доделки + укол (перед анти-эхом)")
    было = len(RED)
    путь = DOM / "core" / "agent.py"
    текст = путь.read_text(encoding="utf-8-sig")
    if "КРУГ66 «ВОПРОС-РАЗРЕШЕНИЕ" in текст:
        ok("детекторы уже стоят — не трогаю")
        return len(RED) == было
    линии = текст.splitlines()
    i = _find_line(линии, "def _is_echo_soft(")
    if i is None:
        bad("якорь «def _is_echo_soft» не найден — детекторы не вживлены")
        return len(RED) == было
    _insert_before(путь, линии, i, DETECTORS_SEAM)
    ok("_asks_permission + _action_failed + _NUDGE_ASK вживлены")
    return len(RED) == было


def фаза_перехват():
    log("-- Фаза 4: цикл хода — вопрос-разрешение перехватывается")
    было = len(RED)
    путь = DOM / "core" / "agent.py"
    текст = путь.read_text(encoding="utf-8-sig")
    if "_asks_permission(ans)" in текст:
        ok("перехват вопроса уже стоит — не трогаю")
        return len(RED) == было
    линии = текст.splitlines()
    i = _find_line(линии, "_parrot = _parroted_template(ans)")
    if i is None:
        bad("якорь анти-эха «_parrot = _parroted_template(ans)» не найден "
            "— перехват не вживлён; пришли core/agent.py архитектору")
        return len(RED) == было
    j = None
    for k in range(i, min(len(линии), i + 40)):
        if линии[k] == "            break":
            j = k
            break
    if j is None:
        bad("в цикле хода не нашёлся «break» анти-эха — перехват не "
            "вживлён; пришли core/agent.py архитектору")
        return len(RED) == было
    _insert_before(путь, линии, j, ASK_INTERCEPT_SEAM)
    ok("вопрос-разрешение -> один укол доделки -> действие (№25 больше "
       "не уходит Создателю вопросом)")
    return len(RED) == было


def фаза_провал():
    log("-- Фаза 5: маршрут действия — провал не финал хода")
    было = len(RED)
    путь = DOM / "core" / "agent.py"
    текст = путь.read_text(encoding="utf-8-sig")
    if "_action_failed(acted.text)" in текст:
        ok("продолжение после провала уже стоит — не трогаю")
        return len(RED) == было
    линии = текст.splitlines()
    i = _find_line(линии, 'acted = self._act(decision["action"])')
    if i is None:
        bad("якорь «acted = self._act(...)» не найден — провал-не-финал "
            "не вживлён; пришли core/agent.py архитектору")
        return len(RED) == было
    j = None
    for k in range(i, min(len(линии), i + 20)):
        if линии[k] == "                return acted":
            j = k
            break
    if j is None:
        bad("после действия не нашёлся «return acted» — провал-не-финал "
            "не вживлён; пришли core/agent.py архитектору")
        return len(RED) == было
    _insert_before(путь, линии, j, FAIL_CONTINUE_SEAM)
    ok("провал инструмента едет мозгу в уколе — №27 не убивает задачу, "
       "мозг ищет другой путь (fix_ears)")
    return len(RED) == было


def фаза_уши():
    log("-- Фаза 6: ОРГАН fix_ears — уши руками дома, без subprocess")
    было = len(RED)
    путь = DOM / "core" / "agent.py"
    текст = путь.read_text(encoding="utf-8-sig")
    if 'if tool == "fix_ears":' in текст:
        ok("орган fix_ears уже стоит — не трогаю")
        return len(RED) == было
    линии = текст.splitlines()
    i = None
    for k in range(len(линии) - 1):
        if линии[k] == "            if tool:" \
                and "from core import customtools as _ct" in линии[k + 1]:
            i = k
            break
    if i is None:
        bad("якорь фолбэка мастерской (if tool: / customtools) не найден "
            "— орган не вживлён; пришли core/agent.py архитектору")
        return len(RED) == было
    _insert_before(путь, линии, i, FIX_EARS_SEAM)
    ok("fix_ears вживлён: матрёшка/zip чинятся в процессе, служба ушей "
       "подхватывает сама; броня круга 39 цела")
    return len(RED) == было


def фаза_витрина():
    log("-- Фаза 7: витрина identity.TOOLS — мозг узнаёт про fix_ears")
    было = len(RED)
    путь = DOM / "core" / "identity.py"
    текст = путь.read_text(encoding="utf-8-sig")
    if '"fix_ears"' in текст:
        ok("fix_ears уже в витрине — не трогаю")
        return len(RED) == было
    линии = текст.splitlines()
    i = _find_line(линии, "TOOLS = (")
    if i is None:
        bad("якорь «TOOLS = (» не найден — витрина не пополнена; пришли "
            "core/identity.py архитектору")
        return len(RED) == было
    j = None
    for k in range(i, min(len(линии), i + 60)):
        if линии[k] == ")":
            j = k
            break
    if j is None:
        bad("в TOOLS не нашёлась закрывающая скобка — витрина не "
            "пополнена")
        return len(RED) == было
    # прошлая запись обязана кончаться запятой — иначе синтаксис умрёт
    п = j - 1
    while п > i and not линии[п].strip():
        п -= 1
    if линии[п].rstrip() and not линии[п].rstrip().endswith(","):
        линии[п] = линии[п].rstrip() + ","
    _insert_before(путь, линии, j, IDENTITY_SEAM)
    ok("fix_ears в витрине инструментов — промпт и меню говорят правду")
    return len(RED) == было


def фаза_зеркало():
    log("-- Фаза 7б: зеркало дома — советует орган, а не кнопку")
    было = len(RED)
    путь = DOM / "core" / "identity.py"
    текст = путь.read_text(encoding="utf-8-sig")
    старая = ('base = "не слышу: модель ушей не найдена — кнопка '
              '85_fix_ears"')
    новая = ('base = "не слышу: модель ушей не найдена — скажи '
             '«почини уши» (орган fix_ears чинит сам), или кнопка 85"')
    if новая in текст:
        ok("зеркало уже советует орган — не трогаю")
        return len(RED) == было
    if старая not in текст:
        log("    .. старой подсказки кнопки 85 в зеркале нет — не трогаю "
            "(живой дом мог уехать вперёд)")
        return len(RED) == было
    путь.write_text(текст.replace(старая, новая, 1), encoding="utf-8")
    ok("зеркало: «скажи почини уши» — быстрый ответ ведёт к органу, "
       "а не к кнопке Создателя")
    return len(RED) == было


def фаза_маршрут_кэша():
    log("-- Фаза 8: маршрут /api/cache_reset — честный жёсткий сброс")
    было = len(RED)
    путь = DOM / "web" / "app.py"
    текст = путь.read_text(encoding="utf-8-sig")
    if '"/api/cache_reset"' in текст:
        ok("маршрут сброса уже стоит — не трогаю")
        return len(RED) == было
    линии = текст.splitlines()
    i = _find_line(линии, 'if __name__ == "__main__":')
    if i is None:
        bad("якорь «if __name__» не найден — маршрут не вживлён; пришли "
            "web/app.py архитектору")
        return len(RED) == было
    вставка = CACHE_ROUTE_SEAM.strip("\n")
    новый = ("\n".join(линии[:i]).rstrip("\n") + "\n\n\n"
             + вставка + "\n\n\n" + "\n".join(линии[i:]))
    путь.write_text(новый, encoding="utf-8")
    ok("/api/cache_reset вживлён: память ответов, мастерская, глаза, "
       "стремление — всё честно чистится, разговор не трогаю")
    return len(RED) == было


def фаза_кнопка():
    log("-- Фаза 9: кнопка 🔄 — живой сброс + перезагрузка без кэша")
    было = len(RED)
    путь = DOM / "web" / "templates" / "chat.html"
    текст = путь.read_text(encoding="utf-8-sig")
    if "КРУГ66 «ЖЁСТКИЙ СБРОС КЭША»" in текст:
        ok("кнопочный блок уже стоит — не трогаю")
        return len(RED) == было
    вставка = CHAT_SEAM.strip("\n")
    если_тела = "</body>"
    if если_тела in текст:
        текст = текст.replace(если_тела, вставка + "\n" + если_тела, 1)
        где = "перед </body> — поздние определения побеждают"
    else:
        текст = текст.rstrip("\n") + "\n\n" + вставка + "\n"
        где = "в конец страницы"
    путь.write_text(текст, encoding="utf-8")
    ok("кнопка 🔄 ожила (%s): сперва /api/cache_reset, потом перезагрузка "
       "без кэша; кнопки нет — вставится рядом с «день»" % где)
    return len(RED) == было


def фаза_синтаксис():
    log("-- Фаза 10: синтаксис + проба ядра (закон 4300 не рвём)")
    было = len(RED)
    for отн in ("core/agent.py", "core/identity.py", "web/app.py"):
        try:
            ast.parse((DOM / отн).read_bytes())
            ok("синтаксис жив: " + отн)
        except SyntaxError as e:
            bad("синтаксис болен: %s — %s (откат: --rollback-66)" % (отн, e))
            return False
    код, вых = run([home_python(), "-c", CORE_PROBE], timeout=240)
    if код == 0 and "ЯДРО_ЖИВО" in вых:
        for л in вых.strip().splitlines():
            if "L0_" in л or "ХВОСТ_СИМВ" in л:
                log("    " + л.strip())
        if "L0_ПЕРЕВАЛЕН_ДО_КРУГА_66" in вых:
            log("    .. честно: L0 дома был полон ДО круга 66 — круг 66 "
                "статику не трогал; чердак доктрины (круг 43) подрежет "
                "её при старте панели, иначе Марфа живёт во фоллбэке — "
                "покажи это архитектору, если увидишь на живом доме")
        ok("проба ядра: закон едет в хвосте хода, круг 66 L0 не тронул")
    else:
        bad("ядро/хвост с законом не собралось — честный откат правки "
            "agent.py: " + tail(вых))
        _откатить_agent()
    return len(RED) == было


def _откатить_agent():
    """Вернуть agent.py из музея (полка круга 66)."""
    корень = DOM / "data" / "patches"
    мои = []
    if корень.exists():
        for п in sorted(корень.iterdir()):
            м = п / "manifest.json"
            if not м.exists():
                continue
            try:
                данные = json.loads(м.read_text(encoding="utf-8-sig"))
            except Exception:
                continue
            if isinstance(данные, dict) and данные.get("круг") == 66:
                копии = sorted(п.glob("core__agent.py.до_операции_*"))
                if копии:
                    мои.append(копии[-1])
    if мои:
        цель = DOM / "core" / "agent.py"
        цель.write_bytes(мои[-1].read_bytes())
        log("    agent.py возвращён из музея: %s"
            % мои[-1].parent.name)
    else:
        bad("музейной копии agent.py нет — откатить нечем, пришли лог "
            "архитектору")


def фаза_проверка():
    log("-- Фаза 11: панель по-настоящему — тест-клиентом в питоне дома")
    было = len(RED)
    код, вых = run([home_python(), "-c", PANEL_PROBE], timeout=300)
    if код == 0 and "ПАНЕЛЬ_ЖИВАЯ_К66" in вых:
        ok("ПАНЕЛЬ ЖИВАЯ: сброс кэша отвечает, кнопка в странице, "
           "детекторы узнают живые фразы лога (№25, №27)")
    else:
        bad("проверка панели не прошла: " + tail(вых)
            + " — откат: --rollback-66")
    return len(RED) == было


def фаза_якорь():
    log("-- Фаза 12: якорь круга — tests/test_alive_k66.py")
    было = len(RED)
    путь = DOM / "tests" / "test_alive_k66.py"
    try:
        путь.parent.mkdir(parents=True, exist_ok=True)
        путь.write_text(TEST_SEAM.lstrip("\n"), encoding="utf-8")
        ok("якорь записан: " + str(путь.relative_to(DOM)))
    except Exception as e:
        bad("якорь не записался: %s" % e)
    return len(RED) == было


def фаза_батарея():
    log("-- Фаза 13: батарея якоря — живой pytest в питоне дома")
    было = len(RED)
    код, вых = run([home_python(), "-m", "pytest",
                    "tests/test_alive_k66.py", "-q", "--no-header"],
                   timeout=300)
    если_пройдено = (код == 0 and ("6 passed" in вых or "passed" in вых))
    if если_пройдено:
        ok("батарея якоря: тесты круга 66 зелёные")
    else:
        bad("батарея не зелёная: " + tail(вых, 4))
    return len(RED) == было


def фаза_урок():
    log("-- Фаза 14: урок круга")
    было = len(RED)
    п = DOM / "journal" / "lessons.json"
    записи = []
    try:
        записи = json.loads(п.read_text(encoding="utf-8-sig"))
    except Exception:
        записи = []
    if not isinstance(записи, list):
        записи = []
    записи.append({
        "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "круг": "круг-66",
        "урок": "круг66-доделка: вопрос-разрешение («запущу и посмотрю?») "
                "— не ответ, а незавершённая задача: у закона доделки "
                "тело в цикле хода (детектор + укол + провал-не-финал); "
                "уши чинит орган fix_ears прямо в процессе — запрет "
                "subprocess круга 39 цел (он для сгенерированного кода); "
                "кнопка кэша бьёт в /api/cache_reset до перезагрузки"
    })
    try:
        п.parent.mkdir(parents=True, exist_ok=True)
        п.write_text(json.dumps(записи, ensure_ascii=False, indent=1),
                     encoding="utf-8")
        ok("урок записан в journal/lessons.json")
    except Exception as e:
        bad("урок не записался: %s" % e)
    return len(RED) == было


# ---------------------------------------------------------------------------
# ПЕРЕЗАПУСК (закон v1.12: маршруты и ядра живут в памяти процесса)
# ---------------------------------------------------------------------------

def _пиды_из_netstat(текст, порт):
    пиды = []
    ищу = ":%d" % порт
    for линия in str(текст or "").splitlines():
        ч = линия.split()
        if len(ч) >= 5 and ч[0].upper().startswith("TCP") \
                and ч[1].endswith(ищу) and ч[3] == "LISTENING":
            try:
                пид = int(ч[4])
            except ValueError:
                continue
            if пид > 0 and пид not in пиды:
                пиды.append(пид)
    return пиды


def _пиды_из_цифр(текст):
    пиды = []
    for линия in str(текст or "").splitlines():
        ч = линия.strip()
        if ч.isdigit() and int(ч) > 0 and int(ч) not in пиды:
            пиды.append(int(ч))
    return пиды


def _пиды_из_wmic_полного(текст, маркер):
    пиды = []
    for линия in str(текст or "").splitlines():
        if маркер not in линия:
            continue
        части = линия.split()
        if not части:
            continue
        последний = части[-1]
        if последний.isdigit():
            п = int(последний)
            if п > 0 and п not in пиды:
                пиды.append(п)
    return пиды


def _панель_пиды(порт):
    try:
        r = subprocess.run(["netstat", "-ano"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=30)
        return _пиды_из_netstat((r.stdout or "") + (r.stderr or ""), порт)
    except Exception:
        return []


def _слуги_пиды(маркер):
    пс = ("Get-CimInstance Win32_Process -Filter \"Name like 'python%%'\" | "
          "Where-Object { $_.CommandLine -like '*%s*' } | "
          "Select-Object -ExpandProperty ProcessId" % маркер)
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", пс],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=45)
        пиды = _пиды_из_цифр((r.stdout or "") + (r.stderr or ""))
        if пиды:
            return пиды
    except Exception:
        pass
    try:
        r = subprocess.run(
            ["wmic", "process", "where", "name like 'python%%'",
             "get", "commandline,processid"],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=45)
        return _пиды_из_wmic_полного((r.stdout or "") + (r.stderr or ""),
                                     маркер)
    except Exception:
        return []


def _поднять(команда):
    try:
        subprocess.Popen(команда, shell=True, cwd=str(DOM),
                         creationflags=getattr(
                             subprocess, "CREATE_NEW_CONSOLE", 0))
        return True
    except Exception as e:
        bad("не смог поднять (%s): %s" % (команда, e))
        return False


def _ждать_http(урл, секунд=90.0, poll=3.0):
    край = time.time() + секунд
    while time.time() < край:
        try:
            with _k66_url.urlopen(урл, timeout=3) as о:
                if о.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(poll)
    return False


def _гет_json(урл):
    try:
        with _k66_url.urlopen(урл, timeout=5) as о:
            return json.loads(о.read().decode("utf-8")), None
    except Exception as e:
        return None, str(e)


def _пост_json(урл):
    try:
        запр = _k66_url.Request(урл, data=b"", method="POST")
        with _k66_url.urlopen(запр, timeout=8) as о:
            return json.loads(о.read().decode("utf-8")), None
    except Exception as e:
        return None, str(e)


def _страница_живая(урл):
    try:
        with _k66_url.urlopen(урл, timeout=8) as о:
            return "КРУГ66" in о.read().decode("utf-8", "replace")
    except Exception:
        return False


def _drive_сердце_живое():
    try:
        rec = json.loads((DOM / "data" / "drive_status.json")
                         .read_text(encoding="utf-8-sig"))
        тс = datetime.fromisoformat(rec["ts"])
        return (datetime.now() - тс).total_seconds() <= 180
    except Exception:
        return False


def фаза_перезапуск(без_перезапуска=False):
    log("-- Фаза 15: ПЕРЕЗАПУСК — закон v1.12: правки без него мертвы")
    было = len(RED)
    if без_перезапуска:
        log("    Создатель запретил (--не-перезапускать) — obey; правки "
            "оживут при ближайшем старте дома (Стоп_Марфа -> Старт_Марфа)")
        return True
    if not sys.platform.startswith("win"):
        log("    перезапуск — право Windows-дома; здесь (репетиция на "
            "Linux) панель уже проверена тест-клиентом — честный пропуск")
        return True

    cfg = {}
    try:
        cfg = json.loads((DOM / "start_marfa.json")
                         .read_text(encoding="utf-8-sig"))
    except Exception:
        cfg = {}
    панель_команда = str(cfg.get("panel_cmd") or "").strip() or (
        "venv\\Scripts\\python.exe -m flask --app web.app run "
        "--host 127.0.0.1 --port 5001")
    drive_команда = str(cfg.get("drive_cmd") or "").strip() or (
        "venv\\Scripts\\python.exe -m core.drive --service")

    порт = 5001
    код, вых = run([home_python(), "-c",
                    "import sys; sys.path.insert(0, '.'); "
                    "from core import config; "
                    "print(getattr(config, 'PORT_WEB', 5001))"])
    if код == 0 and вых.strip().splitlines()[-1].isdigit():
        порт = int(вых.strip().splitlines()[-1])

    панель_пиды = _панель_пиды(порт)
    drive_пиды = _слуги_пиды("core.drive")
    log("    зомби-панель на порту %d: %s"
        % (порт, (панель_пиды or "не жива")))
    log("    зомби-стремление (core.drive --service): %s"
        % (drive_пиды or "не найдено"))

    убил_панель = False
    for пид in панель_пиды:
        log("    останавливаю панель: PID %d — в её памяти живут старые "
            "маршруты и старое ядро без закона доделки" % пид)
        к, в = run(["taskkill", "/F", "/T", "/PID", str(пид)], timeout=60)
        if к == 0:
            убил_панель = True
            ok("панель остановлена: PID %d" % пид)
        else:
            bad("не смог остановить PID %d: %s" % (пид, tail(в)))
    убил_drive = False
    for пид in drive_пиды:
        log("    останавливаю стремление: PID %d — пусть поднимется с "
            "новым агентом" % пид)
        к, в = run(["taskkill", "/F", "/T", "/PID", str(пид)], timeout=60)
        if к == 0:
            убил_drive = True
            ok("стремление остановлено: PID %d" % пид)
        else:
            bad("не смог остановить PID %d: %s" % (пид, tail(в)))
    if not drive_пиды and _drive_сердце_живое():
        log("    стремление не нашлось по командной строке, но сердце "
            "свежее — не трогаю (вслепую не убиваю)")

    if убил_панель or not панель_пиды:
        log("    поднимаю панель заново (своя консоль): " + панель_команда)
        _поднять(панель_команда)
    if убил_drive or (not drive_пиды and not _drive_сердце_живое()):
        log("    поднимаю стремление заново (своя консоль): "
            + drive_команда)
        _поднять(drive_команда)

    log("    жду панель на порту %d (до 90 с)..." % порт)
    панель_жива = _ждать_http("http://127.0.0.1:%d/api/status" % порт)
    if панель_жива:
        ok("панель ожила: /api/status отвечает 200")
    else:
        bad("панель не ожила за 90 с — посмотри её консоль; правки на "
            "диске и оживут при ручном старте (Старт_Марфа)")

    if панель_жива:
        данные, ошибка = _пост_json(
            "http://127.0.0.1:%d/api/cache_reset" % порт)
        if ошибка is None and (данные or {}).get("ok") is True:
            ok("HTTP-вердикт: 🔄 живой — /api/cache_reset чистит кэш "
               "дома: %s" % ", ".join((данные or {}).get("сброшено", {})))
        else:
            bad("HTTP-вердикт: сброс кэша не отвечает: %s"
                % (ошибка or данные))
        if _страница_живая("http://127.0.0.1:%d/chat" % порт):
            ok("HTTP-вердикт: кнопка 🔄 в странице (блок круга 66)")
        else:
            bad("HTTP-вердикт: блока круга 66 нет в странице — F5 с "
                "Ctrl (жёстко), потом снова")

    мозг_урл = "http://127.0.0.1:8082/health"
    код2, вых2 = run([home_python(), "-c",
                      "import sys; sys.path.insert(0, '.'); "
                      "from core import config; "
                      "print(getattr(config, 'BRAIN_URL', "
                      "'http://127.0.0.1:8082'))"])
    if код2 == 0 and вых2.strip().splitlines()[-1].startswith("http"):
        мозг_урл = вых2.strip().splitlines()[-1].rstrip("/") + "/health"
    try:
        with _k66_url.urlopen(мозг_урл, timeout=3) as о:
            жив_мозг = (о.status == 200)
    except Exception:
        жив_мозг = False
    if жив_мозг:
        log("    мозг: жив — не трогаю (круг 66 его не правил)")
    else:
        log("    .. мозг не отвечает (%s): панель жива, но для ответов "
            "Марфы запусти дом целиком (Старт_Марфа)" % мозг_урл)
    return len(RED) == было


# ---------------------------------------------------------------------------
# ОТКАТ (музей Ф75-2)
# ---------------------------------------------------------------------------

def фаза_откат():
    log("-- Откат круга 66 (музей Ф75-2)")
    корень = DOM / "data" / "patches"
    мои = []
    if корень.exists():
        for п in sorted(корень.iterdir()):
            м = п / "manifest.json"
            if not м.exists():
                continue
            try:
                данные = json.loads(м.read_text(encoding="utf-8-sig"))
            except Exception:
                continue
            if not isinstance(данные, dict):
                continue
            if данные.get("круг") != 66 \
                    or "marfa_repair_20" not in str(данные.get("кто", "")):
                continue
            if данные.get("откачен"):
                continue          # полка уже израсходована прежним откатом
            мои.append((п, данные))
    if not мои:
        bad("неизрасходованных полок круга 66 нет — откатывать нечем "
            "(дом уже в состоянии до круга 66)")
        return
    полка, манифест = мои[-1]
    for файл in манифест.get("файлы", []):
        отн = файл.get("путь")
        if not отн:
            continue
        копии = sorted(полка.glob(_музей_имя(отн) + ".до_операции_*"))
        if not копии:
            bad("музейная копия не найдена: " + отн)
            continue
        цель = DOM / отн
        цель.parent.mkdir(parents=True, exist_ok=True)
        цель.write_bytes(копии[-1].read_bytes())
        ok("вернул: " + отн)
    тест = DOM / "tests" / "test_alive_k66.py"
    if тест.exists():
        тест.unlink()
        ok("снял якорь: tests/test_alive_k66.py")
    # полка израсходована — бухгалтерия музея: повторный откат берёт
    # СЛЕДУЮЩУЮ (старейшую неиспользованную) полку, а не ту же снова
    манифест["откачен"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        (полка / "manifest.json").write_text(
            json.dumps(манифест, ensure_ascii=False, indent=1),
            encoding="utf-8")
    except Exception:
        pass
    ok("круг 66 откачен (полка %s израсходована). Перезапуск: "
       "Стоп_Марфа -> Старт_Марфа" % полка.name)
    ещё = list(мои[:-1])
    if ещё:
        ok("круг 66 прогонялся %d раз: полный возврат к кругу 65 — ещё "
           "раз --rollback-66 (осталась полка %s)"
           % (len(мои), ещё[-1][0].name))


# ---------------------------------------------------------------------------
# ГЛАВНЫЙ ХОД
# ---------------------------------------------------------------------------

def main():
    аргументы = sys.argv[1:]
    откат = "--rollback-66" in аргументы
    без_перезапуска = ("--не-перезапускать" in аргументы
                       or "--без-перезапуска" in аргументы)
    log("МАРФА — ремонт круг 66 «ДОДЕЛКА» (24.12.2026)")
    log("дом: " + str(DOM))
    log("python: " + PY)
    log("лог: " + str(LOG.relative_to(DOM)))
    log("фазы: база -> музей -> закон -> детекторы -> перехват -> провал "
        "-> уши -> витрина -> маршрут кэша -> кнопка -> синтаксис/проба "
        "-> проверка -> якорь -> батарея -> ПЕРЕЗАПУСК -> урок")
    log("")
    if откат:
        фаза_откат()
        return
    итоги = []
    итоги.append(("база", фаза_база()))
    if not итоги[-1][1]:
        log("")
        log("-- ИТОГ круга 66: база больна — операция не разрешена, "
            "вслепую не режу")
        return
    итоги.append(("музей", фаза_музей()))
    итоги.append(("закон доделки", фаза_закон()))
    итоги.append(("детекторы", фаза_детекторы()))
    итоги.append(("перехват вопроса", фаза_перехват()))
    итоги.append(("провал не финал", фаза_провал()))
    итоги.append(("орган fix_ears", фаза_уши()))
    итоги.append(("витрина", фаза_витрина()))
    итоги.append(("зеркало ушей", фаза_зеркало()))
    итоги.append(("маршрут кэша", фаза_маршрут_кэша()))
    итоги.append(("кнопка кэша", фаза_кнопка()))
    итоги.append(("синтаксис и ядро", фаза_синтаксис()))
    итоги.append(("проверка панели", фаза_проверка()))
    итоги.append(("якорь", фаза_якорь()))
    итоги.append(("батарея", фаза_батарея()))
    итоги.append(("перезапуск", фаза_перезапуск(без_перезапуска)))
    итоги.append(("урок", фаза_урок()))
    log("")
    log("-- ИТОГ круга 66:")
    log("    зелёных строк: %d, красных: %d" % (len(GREEN), len(RED)))
    for имя, ок_ли in итоги:
        log("    %-22s %s" % (имя, "зелёная" if ок_ли else "КРАСНАЯ"))
    log("    что изменится в живом доме:")
    log("      Марфа: «запущу и посмотрю?» -> укол доделки -> ДЕЙСТВИЕ;")
    log("        подпись промпта подрастёт (~+170 ток: закон едет хвостом) —")
    log("        это живой прибор: цифра выросла = правки доехали")
    log("      «почини уши» -> орган fix_ears: Готово: модель на месте;")
    log("        служба ушей подхватит сама (она не сдаётся, 60 с)")
    log("      🔄 -> сперва /api/cache_reset (память ответов, мастерская,")
    log("        глаза, стремление), потом перезагрузка без кэша")
    log("      провал инструмента (№27) -> мозг ищет другой путь,")
    log("        задача не умирает на ошибке")
    if RED:
        log("    красное — не молчу: пришли logs/k66_repair_*.log")


if __name__ == "__main__":
    main()
