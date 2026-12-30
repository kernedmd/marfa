# -*- coding: utf-8 -*-
"""
МАРФА — круг 69 «ПУЛЬТ» (26.12.2026)

ЧТО СЛУЧИЛОСЬ (доклад Создателя: «закрылась кнопка отправить»):
  пульт круга 68 (кнопки «Что делает Марфа», «Весы промпта», «Проверка
  дома», «Сохранить разговор», «Стоп-слова») прилип к правому нижнему
  углу окна (position:fixed; right:6px; bottom:6px; z-index:99999) —
  ровно туда, где стоит кнопка «Отправить». Кнопка ЖИВА, но пульт сел
  на неё сверху: Создатель пишет, а отправить не может.

ЛЕЧИТ:
  1) ПУЛЬТ ПОДНЯТ НАД СТРОКОЙ РЕЧИ: якорь «якорьПульта» слушает высоту
     строки ввода (#input-area): строка растёт (файл, длинный текст) —
     пульт отъезжает выше вместе с ней. Ниже пульта — только строка речи.
  2) ШТОРКА ВИДНА: панель «Что делает Марфа» раньше открывалась в потоке
     ПОСЛЕ строки ввода — за нижним краем экрана; теперь прилетает
     НАД пультом, где её видно.
  3) ЛЕКАРСТВО ТОЖЕ ЛЕЧИТСЯ: если в корне дома лежит k68_lechenie.py —
     тот же якорь вживляется в его консоль, чтобы при будущем свежем
     доме пульт не вернулся на кнопку.

КАК ЗАПУСКАТЬ:
  положи этот файл в корень дома (C:\\Marfa) и запусти:
      python k69_pult.py
  Правится только шаблон чата. Панель перезапускается лишь если сама
  не подхватит шаблон (терпение 300 сек). Мозг не трогаю.

ПОКА ЛЕЧИТСЯ — СРАЗУ:
  кнопка «Отправить» не нужна: пиши и жми Enter — сообщение уезжает.

ПРАВИЛА БЕЗОПАСНОСТИ:
  - ничего не удаляет: правки — только с бэкапом (data\\patches\\0014\\до_операции);
  - не нашёл якорь — честный отказ, без выдумок; провал проверки — откат из музея;
  - повторный запуск безопасен: всё вжитое пропускается.
"""
import os
import re
import sys
import time
import shutil
import py_compile
import subprocess
import urllib.request
from pathlib import Path
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = Path(__file__).resolve().parent
PORT = os.environ.get('K69_PORT', '5001')
WAIT = int(os.environ.get('K69_WAIT', '300'))
URL = 'http://127.0.0.1:' + PORT
LOGS = ROOT / 'logs'
try:
    LOGS.mkdir(exist_ok=True)
except Exception:
    pass
TS = datetime.now().strftime('%Y%m%d_%H%M%S')
LOG = LOGS / ('k69_pult_' + TS + '.log')
ПАТЧИ = ROOT / 'data' / 'patches' / '0014'
ДО_ОПЕРАЦИИ = ПАТЧИ / 'до_операции'
МАРКЕР = 'якорьПульта'
ЧАТ = 'web/templates/chat.html'

# ---------------------------------------------------------------- утилиты (как у кругов 67-68, проверены)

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


def die(phase, why, do_restore=False):
    log('')
    log('ПРОВАЛ фаза ' + phase + ': ' + why)
    if do_restore:
        restore_all()
    log('дом не тронут дальше — пришли этот лог Создателю')
    sys.exit(1)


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


def restore_all():
    try:
        for f in ДО_ОПЕРАЦИИ.glob('*'):
            rel = f.name.replace('__', '/')
            if (ROOT / rel).exists():
                shutil.copy2(str(f), str(ROOT / rel))
                log('ОТКАТ: ' + rel)
    except Exception as e:
        log('откат не вышел: ' + str(e))


def compile_ok(rel):
    p = ROOT / rel
    if not p.exists():
        return False, 'файла нет'
    try:
        py_compile.compile(str(p), doraise=True)
        return True, ''
    except Exception as e:
        return False, str(e)[:160]


def http_get(path, timeout=3.0):
    try:
        req = urllib.request.Request(URL + path, headers={'User-Agent': 'k69'})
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


def wait_house(seconds):
    t0 = time.time()
    last = ''
    while time.time() - t0 < seconds:
        ok, body = http_get('/chat', 3.0)
        if ok and body:
            return True, body, time.time() - t0
        ok, body = http_get('/', 3.0)
        if ok and body:
            return True, body, time.time() - t0
        if int(time.time() - t0) % 30 == 0 and int(time.time() - t0) > 0:
            now = 'жду дом: ' + str(int(time.time() - t0)) + ' сек'
            if now != last:
                log('     ' + now + ' (панель грузится — терпение круга 69: ' + str(WAIT) + ' сек)')
                last = now
        time.sleep(2.0)
    return False, '', time.time() - t0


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
    try:
        for p in sorted(ROOT.glob('*.py')):
            try:
                if p.resolve() == me or re.search(r'(k\d+|repair|selfheal|doctor|architect|architect_oncall|sync)', p.name):
                    continue
                t = p.read_text(encoding='utf-8', errors='ignore')
            except Exception:
                continue
            if 'app.py' in t and ('app.run' in t or 'Popen' in t or 'subprocess' in t):
                return p
    except Exception:
        pass
    return None


def start_house():
    launcher = find_launcher()
    flags = (0x00000008 | 0x00000200) if os.name == 'nt' else 0
    console = LOGS / ('k69_house_console_' + TS + '.log')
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


# ---------------------------------------------------------------- хирургия

def прилепи(текст, старый, новый):
    """Замена, терпимая к CRLF: если в тексте винтажные переносы — примеряю их и к игле."""
    if старый in текст:
        return текст.replace(старый, новый, 1)
    if '\r\n' in текст:
        ст2 = старый.replace('\n', '\r\n')
        н2 = новый.replace('\n', '\r\n')
        if ст2 in текст:
            return текст.replace(ст2, н2, 1)
    return None


П1_СТАРЫЙ = "box.style.cssText = 'position:fixed;right:6px;bottom:6px;z-index:99999;display:flex;"
П1_НОВЫЙ = "box.style.cssText = 'position:fixed;right:6px;bottom:84px;z-index:99999;display:flex;"
П1_УЖЕ = 'bottom:84px;z-index:99999'

П2_СТАРЫЙ = "пан.style.cssText = 'display:none;background:#fffdf7;border:1px solid #9a8c6a;"
П2_НОВЫЙ = "пан.style.cssText = 'position:fixed;right:6px;bottom:300px;display:none;background:#fffdf7;border:1px solid #9a8c6a;"
П2_УЖЕ = "пан.style.cssText = 'position:fixed;right:6px;bottom:300px;"

П3_СТАРЫЙ = (
    "document.body.appendChild(пан);\n"
    "  document.body.appendChild(box);"
)
П3_НОВЫЙ = (
    "document.body.appendChild(пан);\n"
    "  document.body.appendChild(box);\n"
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

УРОК_МД = '''# Круг 69 «ПУЛЬТ» — урок дому

## Что случилось
Пульт круга 68 (плавающие кнопки) прилип к правому нижнему углу окна —
туда, где стоит кнопка «Отправить». Кнопка была жива, но пульт сел на неё
сверху (z-index:99999): Создатель пишет, а отправить не может.

## Законы пульта (для всех будущих плавающих органов дома)
1. ПЛАВАЮЩЕЕ НЕ ЗАКРЫВАЕТ РЕЧЬ: ничего с position:fixed в нижнем углу
   не смеет стоять на строке ввода и её кнопках. Вживляя плавающее —
   проверяй, ЧТО оно закрывает: elementFromPoint по центру «Отправить»
   должен возвращать кнопку, а не пульт.
2. ЯКОРЬ К СТРОКЕ: нижний край плавающего = верх строки речи + запас;
   строка растёт — пульт отъезжает (якорьПульта слушает #input-area).
3. ШТОРКА ДОЛЖНА БЫТЬ ВИДНА: панель пульта открывается НАД ним,
   а не в потоке после строки ввода (за краем экрана).
4. ENTER ВСЕГДА ДОСТАВЛЯЕТ: пока пульт болеет, Enter отправляет —
   сообщения Создателя не теряются.

## Приказы Марфе
- вживляя новый плавающий орган — сразу пиши его якорь к строке речи;
- перед докладом «готово» — взгляни глазами Создателя: не закрыл ли
  чужую кнопку; закрыл — подними, как это сделал круг 69.
'''

ИТОГ = []


def итог(имя, статус):
    ИТОГ.append((имя, статус))


def phase0_база():
    log('-- Фаза 0: база жива')
    if not (ROOT / 'web' / 'app.py').exists():
        log('НЕТ РЯДОМ web/app.py — я должен лежать в корне дома (C:\\Marfa)')
        log('переложи k69_pult.py в корень дома и запусти: python k69_pult.py')
        sys.exit(1)
    log('OK  дом опознан: ' + str(ROOT))


def phase1_разведка():
    log('-- Фаза 1: разведка — где пульт, что с кнопкой')
    R = {}
    p = ROOT / ЧАТ
    if not p.exists():
        log('НЕТ  нет файла ' + ЧАТ)
        итог('разведка', 'НЕТ: шаблона чата нет')
        sys.exit(1)
    html, enc = read_any(p)
    if html is None:
        log('НЕТ  ' + ЧАТ + ' не читается')
        итог('разведка', 'НЕТ: шаблон не читается')
        sys.exit(1)
    R['html'] = html
    R['enc'] = enc
    R['scripts'] = html.count('<script')
    if МАРКЕР in html:
        log('OK  пульт круга 68 уже поднят кругом 69 — вживление не нужно')
        R['уже'] = True
    elif 'k68_console' not in html:
        log('НЕТ  пульта круга 68 в шаблоне не нашёл — кнопку закрыло что-то другое')
        log('     пришли Создателю скриншот чата и этот лог — не выдумываю диагноз')
        итог('разведка', 'НЕТ: консоли круга 68 нет')
        sys.exit(1)
    else:
        R['уже'] = False
        if 'Отправить' not in html:
            log('ВНИМ  кнопки «Отправить» в шаблоне не вижу — лечу пульт, но глянь глазами')
        log('OK  пульт круга 68 найден в шаблоне, кодировка ' + str(enc) + ', скриптов: ' + str(R['scripts']))
    return R


def phase2_музей(R):
    if R['уже']:
        итог('музей', 'НЕ ТРЕБУЕТСЯ: правок не будет')
        return
    log('-- Фаза 2: музей «до операции»')
    if ensure_backup(ЧАТ):
        итог('музей', 'OK: шаблон под защитой')
    else:
        итог('музей', 'НЕТ: бэкап не вышел')
        sys.exit(1)


def phase3_вживление(R):
    if R['уже']:
        итог('вживление', 'OK (уже вжито кругом 69)')
        return
    log('-- Фаза 3: вживление — три стежка одним заходом')
    html = R['html']
    стежки = [
        ('пульт поднят (bottom:6px -> 84px)', П1_СТАРЫЙ, П1_НОВЫЙ, П1_УЖЕ),
        ('шторка закреплена над пультом', П2_СТАРЫЙ, П2_НОВЫЙ, П2_УЖЕ),
        ('якорь к строке речи', П3_СТАРЫЙ, П3_НОВЫЙ, МАРКЕР),
    ]
    вн= 0
    уже = 0
    for имя, старый, новый, маркер_уже in стежки:
        if маркер_уже in html:
            log('OK  ' + имя + ': уже вжит — пропускаю')
            уже += 1
            continue
        рез = прилепи(html, старый, новый)
        if рез is None:
            log('НЕТ  ' + имя + ': якорь для замены не нашёл — не выдумываю')
            итог('вживление', 'НЕТ: ' + имя)
            restore_one(ЧАТ)
            sys.exit(1)
        html = рез
        log('OK  ' + имя)
        вн += 1
    write_any(ROOT / ЧАТ, html, R['enc'])
    R['html'] = html
    итог('вживление', 'OK: ' + str(вн) + ' стежка, ' + str(уже) + ' уже было')


def phase4_проверка(R):
    if R['уже']:
        итог('проверка файла', 'OK (файл не менялся)')
        return
    log('-- Фаза 4: проверка вжитого')
    html, _ = read_any(ROOT / ЧАТ)
    if html is None:
        итог('проверка файла', 'НЕТ: файл не читается')
        restore_one(ЧАТ)
        sys.exit(1)
    ок = True
    if МАРКЕР not in html:
        log('НЕТ  якоря «якорьПульта» в файле')
        ок = False
    if П1_СТАРЫЙ in html:
        log('НЕТ  пульт всё ещё сидит на кнопке (bottom:6px)')
        ок = False
    if html.count('<script') != R['scripts'] or html.count('</script>') != R['scripts']:
        log('НЕТ  стройность шаблона нарушена (число <script> изменилось)')
        ок = False
    if 'Отправить' not in html:
        log('НЕТ  кнопка «Отправить» пропала из шаблона')
        ок = False
    if 'k68_console' not in html:
        log('НЕТ  консоль круга 68 пропала целиком')
        ок = False
    if ок:
        log('OK  шаблон цел: пульт поднят, якорь вжит, «Отправить» на месте')
        итог('проверка файла', 'OK: шаблон цел')
    else:
        итог('проверка файла', 'НЕТ: смотрите строки выше')
        restore_one(ЧАТ)
        sys.exit(1)


def phase5_лекарство():
    log('-- Фаза 5: лекарство тоже лечится (k68_lechenie.py, если лежит в корне)')
    p = ROOT / 'k68_lechenie.py'
    if not p.exists():
        log('не лежит — пропускаю без обид')
        итог('лекарство к68', 'НЕТ ФАЙЛА: в корне нет k68_lechenie.py')
        return
    code, enc = read_any(p)
    if code is None:
        log('НЕТ  k68_lechenie.py не читается — не трогаю')
        итог('лекарство к68', 'НЕТ: не читается')
        return
    if 'k68_console' not in code:
        log('в нём нет консоли круга 68 (другая ревизия?) — не трогаю')
        итог('лекарство к68', 'НЕ ТРОГАЛ: консоли в нём нет')
        return
    if МАРКЕР in code:
        log('OK  лекарство к68 уже лечено кругом 69')
        итог('лекарство к68', 'OK (уже лечено)')
        return
    нов = code
    for имя, старый, новый in (
        ('пульт', П1_СТАРЫЙ, П1_НОВЫЙ),
        ('шторка', П2_СТАРЫЙ, П2_НОВЫЙ),
        ('якорь', П3_СТАРЫЙ, П3_НОВЫЙ),
    ):
        рез = прилепи(нов, старый, новый)
        if рез is None:
            log('НЕТ  стежок «' + имя + '» в лекарстве не нашёл — оставляю как было')
            итог('лекарство к68', 'НЕТ: стежок не найден (' + имя + ')')
            return
        нов = рез
    ensure_backup('k68_lechenie.py')
    write_any(p, нов, enc)
    ок, почему = compile_ok('k68_lechenie.py')
    if ок:
        log('OK  лекарство к68 лечено и компилируется — будущий свежий дом не получит пульт на кнопку')
        итог('лекарство к68', 'OK: якорь и в лекарстве')
    else:
        log('НЕТ  лекарство после правки не компилируется (' + почему + ') — откат лекарства')
        restore_one('k68_lechenie.py')
        итог('лекарство к68', 'НЕТ: откат из музея')


def phase6_урок():
    log('-- Фаза 6: урок круга 69 — приказы дому')
    try:
        ПАТЧИ.mkdir(parents=True, exist_ok=True)
        (ПАТЧИ / 'урок_к69_ПУЛЬТ.md').write_text(УРОК_МД, encoding='utf-8')
        log('OK  приказы записаны: data\\patches\\0014\\урок_к69_ПУЛЬТ.md')
        итог('урок', 'OK')
    except Exception as e:
        log('НЕТ  урок не записался: ' + str(e)[:120])
        итог('урок', 'НЕТ')


def phase7_перезапуск():
    log('-- Фаза 7: перезапуск — правка мертва без перезапуска (терпение ' + str(WAIT) + ' сек)')
    ok, body = http_get('/chat', 3.0)
    if not ok or not body:
        ok, body = http_get('/', 3.0)
    if ok and МАРКЕР in body:
        log('OK  панель уже несёт якорь круга 69 — перезапуск не нужен')
        итог('перезапуск', 'OK: не нужен — панель подхватила шаблон сама')
        return True
    if ok:
        log('панель жива, но якоря на странице нет (шаблон в кэше) — перезапускаю панель')
        n = kill_port()
        if n:
            log('OK  старая панель остановлена (' + str(n) + ' процесс(ов))')
        else:
            log('слушателя не нашёл — видимо, панель только что упала; просто поднимаю')
        time.sleep(3)
    else:
        log('слушателя на порту ' + PORT + ' не было — дом стоял, поднимаю панель')
    how = start_house()
    if not how:
        log('НЕТ  запускатель не найден — подними панель как обычно руками, я подожду ' + str(WAIT) + ' сек')
    else:
        log('OK  дом запущен (' + how + ')')
    up, body, secs = wait_house(WAIT)
    if up and МАРКЕР in body:
        log('OK  ПЕРЕЗАПУСК ПОДТВЕРЖДЁН: панель поднялась за ' + str(int(secs)) + ' сек и несёт якорь — правка живая')
        итог('перезапуск', 'OK: ' + str(int(secs)) + ' сек, якорь живой')
        return True
    if up:
        log('панель поднялась за ' + str(int(secs)) + ' сек, но якоря на странице не вижу')
        итог('перезапуск', 'ЧАСТИЧНО: панель жива, якоря нет')
        return True
    log('НЕТ  панель не поднялась за ' + str(WAIT) + ' сек — шаблон лечен на диске; подними Автозапуск_Марфы.bat руками')
    итог('перезапуск', 'НЕТ: не дождался — подними руками')
    return False


def phase8_приёмка():
    log('-- Фаза 8: приёмка — живой дом, не песочница')
    ok, html = http_get('/chat', 5.0)
    if not ok or not html:
        ok, html = http_get('/', 5.0)
    if not ok or not html:
        log('НЕТ  панель не отвечает — приёмка не состоялась; подними дом и пришли лог Создателю')
        итог('приёмка', 'НЕТ: панель молчит')
        return
    checks = []
    checks.append(('пульт круга 68 на месте', 'k68_console' in html))
    checks.append(('якорь пульта вжит', МАРКЕР in html))
    checks.append(('пульт больше не сидит на кнопке (низ 84px)', 'bottom:84px' in html))
    checks.append(('кнопка «Отправить» в странице', 'Отправить' in html))
    for имя, рез in checks:
        log(('OK  ' if рез else 'НЕТ  ') + имя)
    all_ok = all(рез for _, рез in checks)
    log('ПРИЁМКА: ' + ('панель жива, пульт поднят, кнопка «Отправить» открыта' if all_ok
                       else 'не всё зелёное — смотри строки НЕТ выше'))
    итог('приёмка', 'OK: всё зелёное' if all_ok else 'ЧАСТИЧНО: есть НЕТ')


def phase9_сводка():
    log('')
    log('-- СВОДКА КРУГА 69 «ПУЛЬТ»')
    for имя, статус in ИТОГ:
        log('  %-30s %s' % (имя, статус))
    log('')
    log('Пульт поднят над строкой речи; пока панель перезапускается — Enter отправляет сам.')
    log('Пришли лог Создателю: ' + str(LOG))


def main():
    log('МАРФА — круг 69 «ПУЛЬТ» (' + datetime.now().strftime('%d.%m.%Y %H:%M') + ')')
    log('дом: ' + str(ROOT))
    log('python: ' + sys.executable)
    log('лог: ' + str(LOG))
    log('фазы: база -> разведка -> музей -> вживление -> проверка -> лекарство к68 -> урок -> перезапуск -> приёмка -> сводка')
    log('')
    R = {}
    try:
        phase0_база()
        R = phase1_разведка()
        phase2_музей(R)
        phase3_вживление(R)
        phase4_проверка(R)
    except SystemExit:
        phase9_сводка()
        raise
    for ф in (phase5_лекарство, phase6_урок):
        try:
            ф()
        except Exception as e:
            log('НЕТ  фаза споткнулась (' + str(e)[:120] + ') — иду дальше, это не смертельно')
    try:
        phase7_перезапуск()
    except Exception as e:
        log('НЕТ  перезапуск споткнулся (' + str(e)[:120] + ') — подними панель руками и пришли лог')
    try:
        phase8_приёмка()
    except Exception as e:
        log('НЕТ  приёмка споткнулась (' + str(e)[:120] + ')')
    phase9_сводка()


if __name__ == '__main__':
    main()
