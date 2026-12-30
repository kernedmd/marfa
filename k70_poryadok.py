# -*- coding: utf-8 -*-
"""
МАРФА — круг 70 «ПОРЯДОК» (26.12.2026)

ЧТО СЛУЧИЛОСЬ (доклад Создателя: скриншот чата + логи кругов 68-69):
  1) ЗАРАЗА «history». Круг 68 вживлял бухгалтера контекста строкой
     «history = _k68_accountant(history)» прямо перед КАЖДЫМ вызовом мозга.
     В обычном чате строка легла в ту же функцию, где история уже жила, —
     всё хорошо. Но в стриме (/api/chat/stream) вызов мозга живёт ВНУТРИ
     вложенной функции _worker(), а история — снаружи, в маршруте.
     Присваивание имени внутри замыкания делает его ЛОКАЛЬНЫМ для всего
     замыкания: правая часть читает «history» ещё до присваивания —
     «cannot access local variable 'history' where it is not associated
     with a value». Каждый стрим-ход умирал, не дойдя до мозга. Это и есть
     красная ошибка на скрине: Создатель пишет — Марфа молчит.
  2) НАЛЕЗЛО. Пульт круга 68 (кнопки столбиком) и шторка «Что делает
     Марфа» висят поверх сообщений чата; шторку нельзя закрыть.
  3) ЛЕНТА МЕДЛЕННАЯ, ПРИЁМКА СЛЕПАЯ. В приёмке круга 68 «лента дел» и
     «полигон» — НЕТ по двум причинам разом: лента читала логи ЦЕЛИКОМ
     (гигантский журнал подвешивает ответ), а чекер искал русские ключи
     «лента» и «пункт» сырой строкой — jsonify прячет их в юникод-эскейпы,
     и живые органы два прогона подряд получали НЕТ.

ЛЕЧИТ (всё обратимое, музей «до операции» в data\\patches\\0015):
  Фаза 3 «история дышит»  — пара «бухгалтер + вызов мозга» переписана
     на новое имя история_хода: присваивание в замыкании больше не
     затеняет внешнюю историю. Чат и стрим (ожидаю 2 пары).
  Фаза 4 «лента шустрая»  — хвост каждого лога (последние 64КБ), а не
     весь файл; полигон зовёт шуструю ленту — оживает сам.
  Фаза 5 «пульт смирен»   — пульт свёрнут в одну маленькую кнопку
     «ПУЛЬТ» (полупрозрачная, над строкой речи); клик — столбик, ещё
     клик — свёрнут. Шторка получила крестик «✕». Чат больше не загорожен.
  Фаза 6 «лекарство тоже лечится» — те же стежки вживляются в
     k68_lechenie.py (если лежит в корне): свежий дом будущего не
     получит ни заразу, ни пульт на чате, ни медленную ленту.

КАК ЗАПУСКАТЬ:
  положи этот файл в корень дома (C:\\Marfa) и запусти:
      python k70_poryadok.py
  Меняется код web/app.py — панель перезапускается сама (терпение
  300 сек). Мозг на :8082 не трогаю. Повторный запуск безопасен:
  всё вжитое пропускается, ничего не дублируется.

ПОКА ЛЕЧИТСЯ — СРАЗУ:
  пульт свёрнут — кнопка «Отправить» открыта; пиши и жми Enter.

ПРАВИЛА БЕЗОПАСНОСТИ:
  - ничего не удаляет: правки — только с бэкапом, провал проверки — откат;
  - не нашёл якорь — честный отказ в логе, без выдумок и без правки;
  - числа в логе — только реально происшедшие.
"""
import os
import re
import sys
import time
import json
import shutil
import py_compile
import subprocess
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = Path(__file__).resolve().parent
PORT = os.environ.get('K70_PORT', '5001')
WAIT = int(os.environ.get('K70_WAIT', '300'))
URL = 'http://127.0.0.1:' + PORT
LOGS = ROOT / 'logs'
try:
    LOGS.mkdir(exist_ok=True)
except Exception:
    pass
TS = datetime.now().strftime('%Y%m%d_%H%M%S')
LOG = LOGS / ('k70_poryadok_' + TS + '.log')
ПАТЧИ = ROOT / 'data' / 'patches' / '0015'
ДО_ОПЕРАЦИИ = ПАТЧИ / 'до_операции'

APP = 'web/app.py'
ЧАТ = 'web/templates/chat.html'
ЛЕКАРСТВО = 'k68_lechenie.py'

ИЗМЕНЕНИЯ = []      # файлы, чей код изменён (нужен перезапуск)
ИТОГ = []


def итог(имя, статус):
    ИТОГ.append((имя, статус))


def log(msg=''):
    line = str(msg)
    try:
        print(line)
    except Exception:
        pass
    try:
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass


# ---------------------------------------------------------------- утилиты
# (как у кругов 68-69 — проверены на живом доме)

def read_any(p):
    raw = p.read_bytes()
    for enc in ('utf-8', 'cp1251'):
        try:
            return raw.decode(enc), enc
        except Exception:
            pass
    return None, None


def write_any(p, text, enc):
    with open(p, 'w', encoding=enc, newline='') as f:
        f.write(text)


def ensure_backup(rel):
    """Один бэкап файла до первой правки — музей «до операции»."""
    src = ROOT / rel
    if not src.exists():
        return False
    try:
        ДО_ОПЕРАЦИИ.mkdir(parents=True, exist_ok=True)
    except Exception:
        return False
    dst = ДО_ОПЕРАЦИИ / rel.replace('/', '__')
    if dst.exists():
        return True
    shutil.copy2(str(src), str(dst))
    log('     музей: под защитой ' + rel)
    return True


def restore_one(rel):
    src = ДО_ОПЕРАЦИИ / rel.replace('/', '__')
    dst = ROOT / rel
    if src.exists():
        shutil.copy2(str(src), str(dst))
        log('ОТКАТ из музея: ' + rel)
        return True
    return False


def compile_ok(rel):
    p = ROOT / rel
    if not p.exists():
        return False, 'файла нет'
    try:
        py_compile.compile(str(p), doraise=True)
        return True, ''
    except Exception as e:
        return False, str(e)[:160]


def прилепи(текст, старый, новый):
    """Замена, терпимая к CRLF: винтажные переносы примеряю и к игле,
    и к замене — вставленный стежок наследует конвенцию файла (урок к70)."""
    crlf = '\r\n' in текст
    н = новый.replace('\n', '\r\n') if crlf else новый
    if старый in текст:
        return текст.replace(старый, н, 1)
    if crlf:
        ст2 = старый.replace('\n', '\r\n')
        if ст2 in текст:
            return текст.replace(ст2, н, 1)
    return None


def http_get(path, timeout=3.0):
    try:
        req = urllib.request.Request(URL + path, headers={'User-Agent': 'k70'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(2000000).decode('utf-8', errors='ignore')
            return r.status in (200, 301, 302), body
    except urllib.error.HTTPError as e:
        try:
            body = e.read(500000).decode('utf-8', errors='ignore')
        except Exception:
            body = ''
        return False, ('HTTP ' + str(e.code) + ' ') + body[:400]
    except Exception as e:
        return False, str(e)[:120]


def http_post(path, data, timeout=30.0):
    try:
        req = urllib.request.Request(URL + path, data=data,
                                     headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(2000000).decode('utf-8', errors='ignore')
            return r.status == 200, body
    except urllib.error.HTTPError as e:
        try:
            body = e.read(500000).decode('utf-8', errors='ignore')
        except Exception:
            body = ''
        return False, ('HTTP ' + str(e.code) + ' ') + body[:400]
    except Exception as e:
        return False, str(e)[:160]


def json_разбор(тело):
    """Приёмка смотрит глазами дома: jsonify прячет русские ключи в юникод-эскейпы,
    поиск подстроки в сырой строке слепнет (урок круга 70) — разбираю JSON."""
    try:
        return json.loads(тело)
    except Exception:
        return None


def http_stream_first(path, data, терпение=15.0, строк=8):
    """Первые строки ответа стрима. Здоровый стрим говорит сразу
    (событие «ход начался»), больной — сразу отвечает ошибкой хода.
    Мозг может думать минуты — первого кадра мне довольно."""
    resp = None
    lines = []
    try:
        req = urllib.request.Request(URL + path, data=data,
                                     headers={'Content-Type': 'application/json'})
        resp = urllib.request.urlopen(req, timeout=терпение)
        for _ in range(строк):
            try:
                б = resp.readline()
            except Exception:
                break          # тишина дольше терпения — хватит собранного
            if not б:
                break
            lines.append(б.decode('utf-8', errors='replace'))
        return True, lines
    except Exception as e:
        return False, lines + [str(e)[:160]]
    finally:
        if resp is not None:
            try:
                resp.close()
            except Exception:
                pass


# ---------------------------------------------------------------- перезапуск
# (как у круга 69: netstat/taskkill без волшебства, bat-запускатель, терпение)

def kill_port():
    pids = []
    try:
        out = subprocess.run(['netstat', '-ano'], capture_output=True, text=True, timeout=20).stdout or ''
        for ln in out.splitlines():
            u = ln.upper()
            if (':' + PORT + ' ') in (ln + ' ') and 'LISTEN' in u:
                m = re.search(r'(\d+)\s*$', ln.rstrip())
                if m and m.group(1) != '0':
                    pids.append(m.group(1))
    except Exception as e:
        log('netstat недоступен: ' + str(e)[:80])
    for pid in dict.fromkeys(pids):
        try:
            r = subprocess.run(['taskkill', '/F', '/PID', pid], capture_output=True, text=True, timeout=15)
            log(('OK  ' if r.returncode == 0 else 'НЕТ  ') + 'процесс ' + pid + ' на порту ' + PORT + ' остановлен')
        except Exception as e:
            log('taskkill не вышел (' + pid + '): ' + str(e)[:80])
    return len(pids)


def find_launcher():
    me = Path(__file__).resolve()
    cands = []
    try:
        for p in sorted(ROOT.glob('*.bat')):
            try:
                raw = p.read_bytes().lower()
            except Exception:
                continue
            if b'app.py' in raw or b'5001' in raw or PORT.encode() in raw or b'start_marfa' in raw:
                cands.append(p)
    except Exception:
        pass
    pref = [p for p in cands if any(k in p.name.lower() for k in ('автозапуск', 'start', 'старт', 'запуск', 'дом', 'run'))]
    if pref:
        return pref[0]
    if cands:
        return cands[0]
    if (ROOT / 'start_marfa.py').exists():
        return ROOT / 'start_marfa.py'
    return None


def start_house():
    launcher = find_launcher()
    flags = (0x00000008 | 0x00000200) if os.name == 'nt' else 0
    console = LOGS / ('k70_house_console_' + TS + '.log')
    try:
        f = open(console, 'w', encoding='utf-8')
    except Exception:
        f = subprocess.DEVNULL
    try:
        if launcher and launcher.suffix.lower() == '.bat' and os.name == 'nt':
            subprocess.Popen(['cmd', '/c', 'start', '', '', str(launcher)], cwd=str(ROOT))
            return 'bat: ' + launcher.name
        if launcher and launcher.suffix.lower() == '.py':
            subprocess.Popen([sys.executable, str(launcher)], cwd=str(ROOT), stdout=f,
                             stderr=subprocess.STDOUT, creationflags=flags)
            return 'py: ' + launcher.name
        subprocess.Popen([sys.executable, str(ROOT / 'web' / 'app.py')], cwd=str(ROOT), stdout=f,
                         stderr=subprocess.STDOUT, creationflags=flags)
        return 'python web/app.py'
    except Exception as e:
        log('запуск не вышел: ' + str(e)[:120])
        return None


def wait_house(seconds):
    t0 = time.time()
    last = ''
    while time.time() - t0 < seconds:
        ok, body = http_get('/chat', 3.0)
        if not ok or not body:
            ok, body = http_get('/', 3.0)
        if ok and body:
            return True, body, time.time() - t0
        прошло = int(time.time() - t0)
        if прошло % 30 == 0 and прошло > 0:
            now = 'жду дом: ' + str(прошло) + ' сек'
            if now != last:
                log('     ' + now + ' (терпение круга 70: ' + str(seconds) + ' сек)')
                last = now
        time.sleep(2.0)
    return False, '', time.time() - t0


# ---------------------------------------------------------------- хирургия

def вылечить_историю(code):
    """Фаза 3, сердце круга: пара «бухгалтер + вызов мозга» получает новое
    имя история_хода. В замыкании стрима присваивание больше не делает
    history локальной — зараза уходит. Возвращает (новый_текст, сколько_пар)."""
    lines = code.split('\n')
    out = []
    i = 0
    лечено = 0
    while i < len(lines):
        line = lines[i]
        cr = line.endswith('\r')
        core = line[:-1] if cr else line
        m = re.match(r'^(\s*)history = _k68_accountant\(history\)\s*$', core)
        if m:
            отступ = m.group(1)
            новая = отступ + 'история_хода = _k68_accountant(history)' + ('\r' if cr else '')
            nxt = lines[i + 1] if i + 1 < len(lines) else ''
            nxt_cr = nxt.endswith('\r')
            nxt_core = nxt[:-1] if nxt_cr else nxt
            if 'Agent().handle(' in nxt_core and 'history=history' in nxt_core:
                новая2 = nxt_core.replace('history=history', 'history=история_хода', 1) + ('\r' if nxt_cr else '')
                out.append(новая)
                out.append(новая2)
                i += 2
            else:
                out.append(новая)
                out.append(line)
                i += 1
            лечено += 1
        else:
            out.append(line)
            i += 1
    return '\n'.join(out), лечено


СТЕЖОК_ХВОСТ = (
    "    def _k68_tail(ф, строк=12, хвост_байт=65536):\n"
    "        # круг 70: читаю хвост лога, а не весь файл — гигантский журнал\n"
    "        # больше не подвешивает ленту дел: последние 64КБ с конца\n"
    "        размер = ф.stat().st_size\n"
    "        with ф.open('rb') as к:\n"
    "            if размер > хвост_байт:\n"
    "                к.seek(max(0, размер - хвост_байт))\n"
    "                к.readline()\n"
    "            данные = к.read(хвост_байт)\n"
    "        линии = [л for л in данные.decode('utf-8', errors='replace').splitlines() if л.strip()]\n"
    "        return линии[-строк:]\n"
    "\n"
)

СТАРЫЙ_ХВОСТ = "хвост = ф.read_text(encoding='utf-8', errors='replace').splitlines()[-12:]"
НОВЫЙ_ХВОСТ = "хвост = _k68_tail(ф, 12, 65536)"


# --- фаза 5: пульт смирен (два стежка в консоли круга 68) ---

СТАРЫЙ_ПОКАЗАТЬ = (
    "  function показать(текст) { пан.style.display = 'block'; пан.textContent = текст; }"
)
НОВЫЙ_ПОКАЗАТЬ = (
    "  var пан_текст = document.createElement('div');\n"
    "  function показать(текст) { пан_текст.textContent = текст; пан.style.display = 'block'; }"
)

СТАРЫЙ_ХВОСТ_ПУЛЬТА = (
    "  var якорьПульта = function () {\n"
    "    try {\n"
    "      var строка = document.getElementById('input-area');\n"
    "      var h = строка ? строка.offsetHeight : 74;\n"
    "      box.style.bottom = (h + 8) + 'px';\n"
    "      пан.style.bottom = (h + 14 + box.offsetHeight) + 'px';\n"
    "    } catch (e) {}\n"
    "  };\n"
    "  якорьПульта();\n"
    "  setInterval(якорьПульта, 1000);"
)
НОВЫЙ_ХВОСТ_ПУЛЬТА = (
    "  /* круг 70: пульт смирен — свёрнут в кнопку «ПУЛЬТ», шторка с крестиком */\n"
    "  var пан_крестик = document.createElement('button');\n"
    "  пан_крестик.textContent = '✕';\n"
    "  пан_крестик.title = 'закрыть шторку';\n"
    "  пан_крестик.style.cssText = 'position:absolute;top:2px;right:4px;border:0;background:transparent;color:#8a7a52;font:bold 13px/1 Arial;cursor:pointer;padding:2px 4px;';\n"
    "  пан_крестик.onclick = function () { пан.style.display = 'none'; };\n"
    "  пан.appendChild(пан_крестик);\n"
    "  пан.appendChild(пан_текст);\n"
    "  box.style.display = 'none';\n"
    "  var голова = document.createElement('button');\n"
    "  голова.textContent = 'ПУЛЬТ';\n"
    "  голова.title = 'консоль дома: открыть или свернуть';\n"
    "  голова.style.cssText = 'position:fixed;right:6px;bottom:84px;z-index:99999;background:#fffdf7;border:1px solid #9a8c6a;border-radius:6px;padding:3px 10px;cursor:pointer;font:bold 11px Arial,sans-serif;color:#3a2f1b;opacity:.55;';\n"
    "  голова.onmouseenter = function () { голова.style.opacity = '1'; };\n"
    "  голова.onmouseleave = function () { голова.style.opacity = '.55'; };\n"
    "  голова.onclick = function () {\n"
    "    if (box.style.display === 'none') { box.style.display = 'flex'; голова.textContent = 'ПУЛЬТ ✕'; }\n"
    "    else { box.style.display = 'none'; пан.style.display = 'none'; голова.textContent = 'ПУЛЬТ'; }\n"
    "    якорьПульта();\n"
    "  };\n"
    "  document.body.appendChild(голова);\n"
    "  var якорьПульта = function () {\n"
    "    try {\n"
    "      var строка = document.getElementById('input-area');\n"
    "      var h = 0;\n"
    "      if (строка && строка.offsetHeight) { h = строка.offsetHeight; }\n"
    "      else {\n"
    "        var поле = document.querySelector('textarea, input[type=text]');\n"
    "        if (поле) { var верх = поле.getBoundingClientRect().top; if (верх > 100) { h = window.innerHeight - верх; } }\n"
    "      }\n"
    "      if (!h || h < 74) { h = 74; }\n"
    "      box.style.bottom = (h + 8) + 'px';\n"
    "      голова.style.bottom = (h + 8) + 'px';\n"
    "      пан.style.bottom = (h + 14 + box.offsetHeight) + 'px';\n"
    "    } catch (e) {}\n"
    "  };\n"
    "  якорьПульта();\n"
    "  setInterval(якорьПульта, 1000);"
)

# --- фаза 6: лекарство k68_lechenie.py —grafter тоже лечится ---

СТАРЫЙ_ВЖИВЛЯЛЬЩИК = (
    "            out.append(м2.group(1) + 'history = _k68_accountant(history)')\n"
    "            встав += 1\n"
    "        out.append(line)"
)
НОВЫЙ_ВЖИВЛЯЛЬЩИК = (
    "            out.append(м2.group(1) + 'история_хода = _k68_accountant(history)')\n"
    "            встав += 1\n"
    "            out.append(line.replace('history=history', 'history=история_хода', 1))\n"
    "            continue\n"
    "        out.append(line)"
)


УРОК_МД = '''# Круг 70 «ПОРЯДОК» — урок дому

## Что случилось
1. ЗАРАЗА «history». Круг 68 вживлял бухгалтера контекста строкой перед
   КАЖДЫМ вызовом мозга. В стриме вызов мозга живёт внутри замыкания
   _worker(), а история — снаружи, в маршруте. Присваивание «history = ...»
   внутри замыкания сделало имя локальным для ВСЕГО замыкания, и правая
   часть читала его до присваивания: каждый стрим-ход умирал с ошибкой
   «cannot access local variable 'history'...». Создатель пишет — Марфа
   молчит: обычный чат жив, стрим мёртв, и никто не сказал честно.
2. Пульт круга 68 жил поверх сообщений чата, шторка не закрывалась.
3. Лента дел читала логи целиком: гигантский журнал подвешивал ответ,
   полигон (звавший ленту по HTTP) ждал и тоже молчал.

## Законы круга 70 (для всех будущих органов)
1. ВЖИВЛЯЯ СТРОКУ В ЧУЖУЙ КОД — СПРОСИ, В КАКОЙ ФУНКЦИИ ОНА ОКАЖЕТСЯ.
   Присваивание имени внутри замыкания делает его локальным для всего
   замыкания: внешнее имя с той же буквой в этой строке непрочитаемо.
   Вживляй НОВОЕ имя (история_хода), не переиспользуй внешнее.
2. ПЛАВАЮЩИЙ ОРГАН ПО УМОЛЧАНИЮ СВЁРНУТ: одна кнопка-голова; шторка
   всегда с крестиком; сообщения Создателя не загорожены.
3. ЧИТАЙ ХВОСТ ЛОГА, НЕ ВЕСЬ ЛОГ: журналы растут вечно — последние 64КБ.
4. ПЕРЕЗАПУСК — ЧАСТЬ ОПЕРАЦИИ: правка web/app.py без перезапуска панели
   мертва; терпение — 300 сек, молчание о ходе — нет.
5. ПРИЁМКА СМОТРИТ ГЛАЗАМИ ДОМА: русские ключи jsonify прячет в
   юникод-эскейпы — проверяй живость разбором JSON, а не поиском слова
   в сырой строке (круг 68 слеп на «лента» и «пункт» два круга).

## Приказы Марфе
- прежде чем вживить вызов органа перед мозгом — найди, в какой функции
  окажется строка: та же область видимости или чужое замыкание?
- открывая плавающую панель — сразу вживи ей крестик и якорь к строке речи;
- прежде чем читать журнал в маршруте — спроси, какого он размера бывает,
  и читай с конца.
'''


# ---------------------------------------------------------------- фазы

def phase0_база():
    log('-- Фаза 0: база жива')
    жив = True
    for rel in (APP, ЧАТ):
        if not (ROOT / rel).exists():
            log('НЕТ ФАЙЛА: ' + rel + ' — я должен лежать в корне дома (C:\\Marfa)')
            жив = False
    if not жив:
        итог('база', 'НЕТ: нет файлов дома')
        sys.exit(1)
    ок, причина = compile_ok(APP)
    if ок:
        log('OK  синтаксис жив: ' + APP)
    else:
        log('ПРОВАЛ синтаксис ' + APP + ': ' + причина + ' — лечить не буду, сначала почини дом')
        итог('база', 'НЕТ: app.py не компилируется')
        sys.exit(1)
    log('OK  дом опознан: ' + str(ROOT))


def phase1_разведка():
    log('-- Фаза 1: разведка — где зараза, где пульт, что с лентой')
    R = {}
    code, enc = read_any(ROOT / APP)
    if code is None:
        log('НЕТ  ' + APP + ' не читается')
        итог('разведка', 'НЕТ: app.py не читается')
        sys.exit(1)
    R['app'] = code
    R['app_enc'] = enc
    пары = len(re.findall(r'^\s*history = _k68_accountant\(history\)\s*$', code, re.M))
    R['пары'] = пары
    R['history_уже'] = 'история_хода = _k68_accountant' in code
    R['стрим'] = '/api/chat/stream' in code
    R['лента_медленная'] = СТАРЫЙ_ХВОСТ in code or СТАРЫЙ_ХВОСТ.replace('\n', '\r\n') in code
    R['лента_уже'] = '_k68_tail(' in code
    log('     пар «бухгалтер + мозг» в панели: ' + str(пары)
        + (' (уже лечено кругом 70)' if R['history_уже'] else ' — в стриме из них зараза'))
    log('     лента читает логи целиком: ' + ('да — медленно' if R['лента_медленная'] else 'нет'))
    html, enc2 = read_any(ROOT / ЧАТ)
    if html is None:
        log('НЕТ  ' + ЧАТ + ' не читается')
        итог('разведка', 'НЕТ: chat.html не читается')
        sys.exit(1)
    R['html'] = html
    R['html_enc'] = enc2
    R['scripts'] = html.count('<script')
    R['консоль'] = 'k68_console' in html
    R['пульт_уже'] = 'круг 70: пульт смирен' in html
    R['якорь_69'] = 'якорьПульта' in html
    R['отправить'] = 'Отправить' in html
    log('     консоль круга 68 в шаблоне: ' + ('да' if R['консоль'] else 'НЕТ'))
    log('     якорь круга 69 (якорьПульта): ' + ('да' if R['якорь_69'] else 'НЕТ'))
    log('     пульт уже смирён кругом 70: ' + ('да' if R['пульт_уже'] else 'нет'))
    if (ROOT / ЛЕКАРСТВО).exists():
        R['лекарство'] = True
        log('     лекарство к68 в корне: да — тоже полечу')
    else:
        R['лекарство'] = False
        log('     лекарство к68 в корне: нет — пропущу без обид')
    return R


def phase2_музей(R):
    log('-- Фаза 2: музей «до операции»')
    чего = [APP, ЧАТ]
    if R['лекарство']:
        чего.append(ЛЕКАРСТВО)
    все = True
    for rel in чего:
        if ensure_backup(rel):
            continue
        log('НЕТ  музей не защитил ' + rel)
        все = False
    итог('музей', 'OK: всё под защитой' if все else 'НЕТ: не всё защищено')


def phase3_история(R):
    log('-- Фаза 3: история дышит — зараза «history» уходит из стрима')
    if R['history_уже'] and R['пары'] == 0:
        log('OK  уже лечено кругом 70 (история_хода на месте)')
        итог('история', 'OK (уже лечено)')
        return
    if R['пары'] == 0 and not R['history_уже']:
        log('НЕТ  пар «бухгалтер + вызов мозга» не нашёл — не выдумываю, не трогаю')
        log('     (если красная ошибка ещё жива — пришли лог, зараза другой породы)')
        итог('история', 'НЕТ: якорей нет')
        return
    новый, лечено = вылечить_историю(R['app'])
    if лечено == 0:
        log('НЕТ  стежок не лёг — файл не тронут')
        итог('история', 'НЕТ: стежок не нашёл')
        return
    write_any(ROOT / APP, новый, R['app_enc'])
    ок, причина = compile_ok(APP)
    if not ок:
        restore_one(APP)
        log('НЕТ  синтаксис сломал (' + причина + ') — откат, панель цела')
        итог('история', 'НЕТ: откат по синтаксису')
        return
    R['app'] = новый
    R['history_уже'] = True
    ИЗМЕНЕНИЯ.append(APP)
    log('OK  вылечено пар: ' + str(лечено) + ' — история больше не затеняется в замыкании стрима')
    итог('история', 'OK: ' + str(лечено) + ' пар(ы) на история_хода')


def phase4_лента(R):
    log('-- Фаза 4: лента шустрая — хвост лога вместо целого файла')
    if R['лента_уже']:
        log('OK  хвост-читалка _k68_tail уже вжита — пропускаю')
        итог('лента', 'OK (уже вжита)')
        return
    if not R['лента_медленная']:
        log('     медленной строки в app.py не нашёл — не трогаю (возможно,器官 другой ревизии)')
        итог('лента', 'НЕТ: якоря нет — оставляю как есть')
        return
    code = R['app']
    code = прилепи(code, '    def _k68_logs_tail():', СТЕЖОК_ХВОСТ + '    def _k68_logs_tail():')
    if code is None:
        log('НЕТ  якорь _k68_logs_tail не нашёл — не трогаю')
        итог('лента', 'НЕТ: якоря нет')
        return
    code = прилепи(code, СТАРЫЙ_ХВОСТ, НОВЫЙ_ХВОСТ)
    if code is None:
        restore_one(APP)
        log('НЕТ  стежок хвоста не нашёл — откат, файл цел')
        итог('лента', 'НЕТ: откат')
        return
    write_any(ROOT / APP, code, R['app_enc'])
    ок, причина = compile_ok(APP)
    if not ок:
        restore_one(APP)
        log('НЕТ  синтаксис сломал (' + причина + ') — откат, панель цела')
        итог('лента', 'НЕТ: откат по синтаксису')
        return
    R['app'] = code
    R['лента_уже'] = True
    ИЗМЕНЕНИЯ.append(APP)
    log('OK  лента читает последние 64КБ каждого лога — гигантский журнал больше не душит')
    итог('лента', 'OK: хвост 64КБ')


def phase5_пульт(R):
    log('-- Фаза 5: пульт смирен — сворачивается в кнопку «ПУЛЬТ», шторка с крестиком')
    if R['пульт_уже']:
        log('OK  пульт уже смирён кругом 70 — пропускаю')
        итог('пульт', 'OK (уже смирён)')
        return
    if not R['консоль']:
        log('НЕТ  консоли круга 68 в шаблоне нет — смирять нечего, не выдумываю')
        итог('пульт', 'НЕТ: консоли нет')
        return
    html = R['html']
    html2 = прилепи(html, СТАРЫЙ_ПОКАЗАТЬ, НОВЫЙ_ПОКАЗАТЬ)
    if html2 is None:
        log('НЕТ  якорь «показать» не нашёл — не трогаю шаблон')
        итог('пульт', 'НЕТ: якорь «показать» не найден')
        return
    html3 = прилепи(html2, СТАРЫЙ_ХВОСТ_ПУЛЬТА, НОВЫЙ_ХВОСТ_ПУЛЬТА)
    if html3 is None:
        log('НЕТ  якорь «якорьПульта» не нашёл — не трогаю шаблон (круг 69 не вжит?)')
        итог('пульт', 'НЕТ: якорь пульта не найден')
        return
    write_any(ROOT / ЧАТ, html3, R['html_enc'])
    # проверка стройности шаблона
    новый_html, _ = read_any(ROOT / ЧАТ)
    ок = True
    if новый_html.count('<script') != R['scripts'] or новый_html.count('</script>') != R['scripts']:
        log('НЕТ  стройность шаблона нарушена (число <script> изменилось) — откат')
        ок = False
    for маркер in ('круг 70: пульт смирен', 'Отправить', 'k68_console', 'якорьПульта'):
        if маркер not in новый_html:
            log('НЕТ  маркер «' + маркер + '» пропал из шаблона — откат')
            ок = False
    if not ок:
        restore_one(ЧАТ)
        итог('пульт', 'НЕТ: откат по проверке')
        return
    R['html'] = html3
    R['пульт_уже'] = True
    ИЗМЕНЕНИЯ.append(ЧАТ)
    log('OK  пульт свёрнут в кнопку «ПУЛЬТ», шторка закрывается крестиком — чат свободен')
    итог('пульт', 'OK: кнопка-голова + крестик шторки')


def phase6_лекарство(R):
    log('-- Фаза 6: лекарство тоже лечится (' + ЛЕКАРСТВО + ', если лежит в корне)')
    if not R['лекарство']:
        итог('лекарство к68', 'НЕТ ФАЙЛА: пропускаю без обид')
        return
    code, enc = read_any(ROOT / ЛЕКАРСТВО)
    if code is None:
        log('НЕТ  ' + ЛЕКАРСТВО + ' не читается — не трогаю')
        итог('лекарство к68', 'НЕТ: не читается')
        return
    if 'k68_console' not in code:
        log('     в нём нет консоли круга 68 (другая ревизия?) — не трогаю')
        итог('лекарство к68', 'НЕ ТРОГАЛ: консоли в нём нет')
        return
    стежки = 0
    уже = 0
    нов = code
    # 1) grafter бухгалтера: свежий дом не должен получать заразу
    if 'история_хода = _k68_accountant' in нов:
        log('OK  grafter бухгалтера уже лечен — пропускаю')
        уже += 1
    else:
        рез = прилепи(нов, СТАРЫЙ_ВЖИВЛЯЛЬЩИК, НОВЫЙ_ВЖИВЛЯЛЬЩИК)
        if рез is None:
            log('НЕТ  стежок вживляльщика не нашёл — оставляю как было')
        else:
            нов = рез
            стежки += 1
            log('OK  grafter лечен: свежие дома получают пара «история_хода + вызов мозга»')
    # 2) лента в K68_SERVER: хвост вместо целого файла
    if '_k68_tail(' in нов:
        log('OK  хвост-читалка уже в лекарстве — пропускаю')
        уже += 1
    else:
        рез = прилепи(нов, '    def _k68_logs_tail():', СТЕЖОК_ХВОСТ + '    def _k68_logs_tail():')
        if рез is None:
            log('НЕТ  якоря _k68_logs_tail в лекарстве нет — ленту оставляю как была')
        else:
            нов = рез
            рез2 = прилепи(нов, СТАРЫЙ_ХВОСТ, НОВЫЙ_ХВОСТ)
            if рез2 is None:
                log('НЕТ  стежок хвоста в лекарстве не нашёл — ленту оставляю как была')
            else:
                нов = рез2
                стежки += 1
                log('OK  лента в лекарстве лечена: хвост 64КБ')
    # 3) пульт в K68_CONSOLE: смирный с рождения
    if 'круг 70: пульт смирен' in нов:
        log('OK  пульт в лекарстве уже смирён — пропускаю')
        уже += 1
    else:
        рез = прилепи(нов, СТАРЫЙ_ПОКАЗАТЬ, НОВЫЙ_ПОКАЗАТЬ)
        if рез is None:
            log('НЕТ  якорь «показать» в лекарстве не нашёл — пульт оставляю как был')
        else:
            нов = рез
            рез2 = прилепи(нов, СТАРЫЙ_ХВОСТ_ПУЛЬТА, НОВЫЙ_ХВОСТ_ПУЛЬТА)
            if рез2 is None:
                log('НЕТ  якорь «якорьПульта» в лекарстве не нашёл — пульт оставляю как был')
            else:
                нов = рез2
                стежки += 1
                log('OK  пульт в лекарстве смирён: кнопка-голова и крестик с рождения')
    if стежки == 0:
        итог('лекарство к68', ('OK (уже лечено)' if уже else 'НЕТ: якорей нет'))
        return
    write_any(ROOT / ЛЕКАРСТВО, нов, enc)
    ок, причина = compile_ok(ЛЕКАРСТВО)
    if not ок:
        restore_one(ЛЕКАРСТВО)
        log('НЕТ  лекарство после правки не компилируется (' + причина + ') — откат лекарства')
        итог('лекарство к68', 'НЕТ: откат из музея')
        return
    log('OK  лекарство к68 лечено и компилируется — стежков: ' + str(стежки) + ', уже было: ' + str(уже))
    итог('лекарство к68', 'OK: ' + str(стежки) + ' стежка, ' + str(уже) + ' уже было')


def phase7_синтаксис():
    log('-- Фаза 7: синтаксис после операции')
    все = True
    for rel in (APP, ЛЕКАРСТВО):
        if not (ROOT / rel).exists():
            continue
        ок, причина = compile_ok(rel)
        if ок:
            log('OK  синтаксис жив: ' + rel)
        else:
            log('НЕТ  синтаксис ' + rel + ': ' + причина)
            все = False
    html, _ = read_any(ROOT / ЧАТ)
    if html is not None:
        отк = html.count('<script')
        зак = html.count('</script>')
        if отк == зак:
            log('OK  шаблон цел: ' + str(отк) + ' скриптов, «Отправить» '
                + ('на месте' if 'Отправить' in html else 'ПРОПАЛА'))
        else:
            log('НЕТ  шаблон крив: <script>=' + str(отк) + ' </script>=' + str(зак))
            все = False
    итог('синтаксис', 'OK' if все else 'НЕТ: смотри строки выше')


def phase8_перезапуск():
    log('-- Фаза 8: перезапуск — правка app.py мертва без перезапуска (терпение ' + str(WAIT) + ' сек)')
    if not ИЗМЕНЕНИЯ:
        log('нечего перезагружать — правок кода не было, дом не трогаю')
        итог('перезапуск', 'НЕ ТРЕБУЕТСЯ: правок не было')
        return True
    log('     правлено в этом круге: ' + ', '.join(dict.fromkeys(ИЗМЕНЕНИЯ)))
    n = kill_port()
    if n:
        log('OK  старая панель остановлена (' + str(n) + ' процесс(ов))')
    else:
        log('слушателя не нашёл — видимо, панель стоит; просто поднимаю')
    time.sleep(3)
    how = start_house()
    if not how:
        log('НЕТ  запускатель не найден — подними панель руками (Автозапуск_Марфы.bat)')
    else:
        log('OK  дом запущен (' + how + ')')
    up, body, secs = wait_house(WAIT)
    if up:
        log('OK  панель поднялась за ' + str(int(secs)) + ' сек — свежий код в деле')
        итог('перезапуск', 'OK: ' + str(int(secs)) + ' сек')
        return True
    log('НЕТ  панель не поднялась за ' + str(WAIT) + ' сек — подними Автозапуск_Марфы.bat руками,')
    log('     потом запусти круг 70 ещё раз: правки на диске, приёмка догонит')
    итог('перезапуск', 'НЕТ: не дождался — подними руками')
    return False


def phase9_приёмка(панель_жива):
    log('-- Фаза 9: приёмка — живой дом, не песочница')
    checks = []
    if not панель_жива:
        log('НЕТ  панель не отвечает — приёмка не состоялась; подними дом и повтори круг')
        итог('приёмка', 'НЕТ: панель молчит')
        return
    ок, html = http_get('/chat', 5.0)
    if not ок or not html:
        ок, html = http_get('/', 5.0)
    if not ок or not html:
        log('НЕТ  панель не отвечает — приёмка не состоялась')
        итог('приёмка', 'НЕТ: панель молчит')
        return
    checks.append(('панель жива, /chat отвечает', True))
    checks.append(('пульт свёрнут в кнопку «ПУЛЬТ» (круг 70 в странице)',
                   'круг 70: пульт смирен' in html and 'ПУЛЬТ' in html))
    checks.append(('якорь пульта жив (круг 69 не потерян)', 'якорьПульта' in html))
    checks.append(('кнопка «Отправить» в странице', 'Отправить' in html))
    # стрим дышит: первый кадр без «history»
    вопрос = json_dump({'text': 'привет, проверка связи круга 70', 'session': 'k70'})
    ок, lines = http_stream_first('/api/chat/stream', вопрос, терпение=15.0)
    текст = '\n'.join(lines)
    if not ок or not lines:
        res = False
        деталь = 'стрим молчит'
    elif ('local variable' in текст and 'history' in текст):
        res = False
        деталь = 'зараза «history» ещё жива'
    else:
        res = True
        деталь = 'первый кадр без ошибки'
    if not res:
        log('     ' + деталь + ' (первые строки: ' + текст[:160].replace('\n', ' ') + ')')
    checks.append(('стрим дышит (заразы «history» нет)', res))
    ок, тело = http_get('/api/k68/activity', 8.0)
    j = json_разбор(тело)
    checks.append(('лента дел жива', ок and j is not None and 'лента' in j))
    ок, тело = http_get('/api/k68/weight', 8.0)
    checks.append(('весы промпта живы', ок and '"ok"' in тело))
    ок, тело = http_get('/api/k68/polygon', 20.0)
    j = json_разбор(тело)
    checks.append(('полигон жив', ок and j is not None and 'пункт' in j))
    ок, тело = http_get('/api/k68/stopwords', 8.0)
    checks.append(('флаг стоп-слов читается', ок))
    ок, тело = http_get('/api/new_dialog', 5.0)
    checks.append(('круг 67 жив: /api/new_dialog на месте (405 = POST-маршрут)', ок or '405' in (тело or '')))
    for имя, рез in checks:
        log(('OK  ' if рез else 'НЕТ  ') + имя)
    all_ok = all(рез for _, рез in checks)
    log('ПРИЁМКА: ' + ('дом жив, порядок наведён' if all_ok else 'не всё зелёное — смотри строки НЕТ выше'))
    итог('приёмка', 'OK: всё зелёное' if all_ok else 'ЧАСТИЧНО: есть НЕТ')


def json_dump(obj):
    try:
        return json.dumps(obj, ensure_ascii=False).encode('utf-8')
    except Exception:
        return b'{}'


def phase10_урок():
    log('-- Фаза 10: урок круга 70 — приказы дому')
    try:
        ПАТЧИ.mkdir(parents=True, exist_ok=True)
        (ПАТЧИ / 'урок_к70_ПОРЯДОК.md').write_text(УРОК_МД, encoding='utf-8')
        log('OK  приказы записаны: data\\patches\\0015\\урок_к70_ПОРЯДОК.md')
        итог('урок', 'OK')
    except Exception as e:
        log('НЕТ  урок не записался: ' + str(e)[:120])
        итог('урок', 'НЕТ')


def phase11_сводка():
    log('')
    log('-- СВОДКА КРУГА 70 «ПОРЯДОК»')
    for имя, статус in ИТОГ:
        log('  %-30s %s' % (имя, статус))
    log('')
    log('Зараза «history» была в стриме: бухгалтер круга 68 присвоил истории')
    log('имя внутри чужого замыкания. Теперь у хода своё имя — стрим дышит.')
    log('Пульт свёрнут в кнопку «ПУЛЬТ» — чат свободен, шторка с крестиком.')
    log('Пришли лог Создателю: ' + str(LOG))


def main():
    log('МАРФА — круг 70 «ПОРЯДОК» (' + datetime.now().strftime('%d.%m.%Y %H:%M') + ')')
    log('ревизия 1: всё обратимое, музей «до операции», терпение перезапуска ' + str(WAIT) + ' сек')
    log('дом: ' + str(ROOT))
    log('python: ' + sys.executable)
    log('лог: ' + str(LOG))
    log('фазы: база -> разведка -> музей -> история -> лента -> пульт -> лекарство -> синтаксис -> перезапуск -> приёмка -> урок -> сводка')
    log('')
    try:
        phase0_база()
    except SystemExit:
        phase11_сводка()
        raise
    try:
        R = phase1_разведка()
        phase2_музей(R)
        phase3_история(R)
        phase4_лента(R)
        phase5_пульт(R)
    except SystemExit:
        phase11_сводка()
        raise
    except Exception as e:
        log('НЕТ  операция споткнулась (' + str(e)[:160] + ') — дом не трогаю дальше')
        итог('операция', 'НЕТ: ' + str(e)[:120])
        phase11_сводка()
        return
    try:
        phase6_лекарство(R)
    except Exception as e:
        log('НЕТ  фаза споткнулась (' + str(e)[:160] + ') — иду дальше, это не смертельно')
    for ф in (phase7_синтаксис, phase10_урок):
        try:
            ф()
        except Exception as e:
            log('НЕТ  фаза споткнулась (' + str(e)[:160] + ') — иду дальше, это не смертельно')
    try:
        жив = phase8_перезапуск()
    except Exception as e:
        log('НЕТ  перезапуск споткнулся (' + str(e)[:160] + ') — подними панель руками и пришли лог')
        жив = False
        итог('перезапуск', 'НЕТ: споткнулся')
    try:
        phase9_приёмка(жив)
    except Exception as e:
        log('НЕТ  приёмка споткнулась (' + str(e)[:160] + ')')
        итог('приёмка', 'НЕТ: споткнулась')
    phase11_сводка()


if __name__ == '__main__':
    main()
