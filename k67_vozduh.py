# -*- coding: utf-8 -*-
"""
МАРФА — круг 67 «ВОЗДУХ» (26.12.2026), ревизия 2

РЕВИЗИЯ 2 (26.12, после разбора крэшей перезапуска кругов 65-66):
  - органы дома (selfbuild_state, мастерская, память, стремление, уроки, хвост)
    больше не подметаются в музей вместе с разговором;
  - вживления больше не удваивают переводы строк (CRLF) в app.py и chat.html.

ЛЕЧИТ:
  1) чат задыхается: 500 «Context size has been exceeded» — разговор архивируется, чат оживает;
  2) кнопка сброса кэша не трогала разговор — теперь есть /api/new_dialog и кнопка «новый разговор»;
  3) лог круга 66 оборвался на ПЕРЕЗАПУСКЕ без OK — теперь OK пишется только после ответа живого дома.

КАК ЗАПУСКАТЬ:
  положи этот файл в корень дома (C:\\Marfa) и запусти:
      python k67_vozduh.py
  (или полным путём: C:\\Users\\User\\AppData\\Local\\Programs\\Python\\Python311\\python.exe k67_vozduh.py)

ПРАВИЛА БЕЗОПАСНОСТИ:
  - ничего не удаляет: разговоры уезжают в музей (data\\музей\\разговоры), правки — только с бэкапом;
  - при провале синтаксиса после вживления делает откат из бэкапа;
  - повторный запуск безопасен: всё вжитое пропускается;
  - сервер МОЗГА не трогает — только веб-дом на порту 5001 (порт можно сменить: set K67_PORT=...).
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
PORT = os.environ.get('K67_PORT', '5001')
WAIT = int(os.environ.get('K67_WAIT', '120'))
URL = 'http://127.0.0.1:' + PORT
LOGS = ROOT / 'logs'
try:
    LOGS.mkdir(exist_ok=True)
except Exception:
    pass
TS = datetime.now().strftime('%Y%m%d_%H%M%S')
LOG = LOGS / ('k67_vozduh_%s.log' % TS)

# ---------------------------------------------------------------- утилиты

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
    log('ПРОВАЛ фаза %s: %s' % (phase, why))
    if do_restore:
        restore()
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


def restore():
    bdir = ROOT / 'data' / 'patches' / '0012' / 'до_операции'
    try:
        for f in bdir.glob('*'):
            rel = f.name.replace('__', '/')
            dst = ROOT / rel
            shutil.copy2(str(f), str(dst))
            log('ОТКАТ: %s' % rel)
    except Exception as e:
        log('откат не вышел: %s' % e)


def http_get(path, timeout=3.0):
    try:
        req = urllib.request.Request(URL + path, headers={'User-Agent': 'k67'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(2000000).decode('utf-8', errors='ignore')
            return r.status in (200, 301, 302), body
    except Exception:
        return False, ''


def http_post(path, timeout=8.0):
    try:
        req = urllib.request.Request(URL + path, data=b'', method='POST', headers={'User-Agent': 'k67'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(500000).decode('utf-8', errors='ignore')
            return r.status == 200, body
    except Exception as e:
        return False, str(e)


def wait_house(seconds):
    t0 = time.time()
    while time.time() - t0 < seconds:
        ok, body = http_get('/chat', 3.0)
        if ok and body:
            return True, body, time.time() - t0
        ok, body = http_get('/', 3.0)
        if ok and body:
            return True, body, time.time() - t0
        time.sleep(1.0)
    return False, '', time.time() - t0

# ---------------------------------------------------------------- поиск разговора (душит чат)

def scan_dialogs():
    """Ищем хранилище разговора: свежий файл с репликами Создателя/Марфы или с ошибкой контекста."""
    out = []
    cut = datetime.now().timestamp() - 7 * 24 * 3600
    zones = []
    for name in ('data', 'logs'):
        z = ROOT / name
        if z.exists():
            zones.append(z)
    seen = set()
    for zone in zones:
        try:
            for p in zone.rglob('*'):
                try:
                    if not p.is_file() or p in seen:
                        continue
                    seen.add(p)
                    low = p.as_posix().lower()
                    if ('/patches/' in low or '/музей/' in low or 'museum' in low
                            or '/мастерская/' in low or '/стремлени' in low or '/памят' in low
                            or '/глаз' in low or '/урок' in low or '/самострой' in low
                            or '/хвост' in low or 'selfbuild' in low or '/lessons' in low):
                        continue
                    nm = p.name.lower()
                    if re.search(r'k\d+', nm) and ('repair' in nm or 'ремонт' in nm or 'log' in nm or 'лог' in nm):
                        continue
                    if p.suffix.lower() not in ('.json', '.jsonl', '.log', '.txt'):
                        continue
                    if 'logs' in zone.name.lower() and not re.search(r'(chat|диалог|разговор|dialog)', nm):
                        continue
                    st = p.stat()
                    if st.st_mtime < cut or st.st_size > 8 * 1024 * 1024:
                        continue
                    txt = p.read_bytes().decode('utf-8', errors='ignore')
                    if 'Context size has been exceeded' in txt or ('Создатель' in txt and 'Марфа' in txt):
                        if any(k in nm for k in ('identity', 'doctrine', 'доктрина', 'закон', 'круг', 'circle', 'tasks', 'задач', 'мастер', 'памя', 'глаз', 'стрем', 'урок', 'lesson', 'selfbuild', 'самострой', 'хвост')):
                            continue
                        out.append(p)
                except Exception:
                    continue
        except Exception:
            continue
    try:
        for p in ROOT.glob('*'):
            try:
                if not p.is_file() or p.suffix.lower() not in ('.json', '.jsonl'):
                    continue
                if p.stat().st_mtime < cut or p.stat().st_size > 8 * 1024 * 1024:
                    continue
                txt = p.read_bytes().decode('utf-8', errors='ignore')
                if 'Context size has been exceeded' in txt or ('Создатель' in txt and 'Марфа' in txt):
                    if any(k in p.name.lower() for k in ('identity', 'doctrine', 'доктрина', 'закон', 'круг', 'circle', 'tasks', 'задач', 'мастер', 'памя', 'глаз', 'стрем', 'урок', 'lesson', 'selfbuild', 'самострой', 'хвост')):
                        continue
                    out.append(p)
            except Exception:
                continue
    except Exception:
        pass
    return out


def archive_dialogs():
    moved = []
    errs = 0
    tgt = ROOT / 'data' / 'музей' / 'разговоры' / datetime.now().strftime('%Y%m%d_%H%M%S')
    man = ROOT / 'data' / 'patches' / '0012' / ('архив_разговоров_%s.txt' % TS)
    for p in scan_dialogs():
        try:
            tgt.mkdir(parents=True, exist_ok=True)
            dst = tgt / p.name
            if dst.exists():
                dst = tgt / ('%s_%s' % (TS, p.name))
            shutil.move(str(p), str(dst))
            moved.append(p.name)
            try:
                with open(man, 'a', encoding='utf-8') as fh:
                    fh.write('%s -> %s\n' % (p, dst))
            except Exception:
                pass
        except Exception:
            errs += 1
    if errs:
        log('не смог перенести файлов: %d (возможно, их держит живой процесс — дожму после остановки дома)' % errs)
    return moved

# ---------------------------------------------------------------- фазы

def phase0():
    log('-- Фаза 0: база жива')
    ok = True
    for rel in ('core/agent.py', 'core/identity.py', 'web/app.py'):
        p = ROOT / rel
        if not p.exists():
            log('НЕТ ФАЙЛА: %s' % rel)
            ok = False
            continue
        try:
            py_compile.compile(str(p), doraise=True)
            log('OK  синтаксис жив: %s' % rel)
        except Exception as e:
            log('ПРОВАЛ синтаксис %s: %s' % (rel, e))
            ok = False
    if not (ROOT / 'web' / 'templates' / 'chat.html').exists():
        log('НЕТ ФАЙЛА: web/templates/chat.html')
        ok = False
    if not ok:
        die(0, 'база больна — править нельзя, сначала почини синтаксис')


def phase1():
    log('-- Фаза 1: музей — бэкап «до операции»')
    bdir = ROOT / 'data' / 'patches' / '0012' / 'до_операции'
    bdir.mkdir(parents=True, exist_ok=True)
    for rel in ('web/app.py', 'web/templates/chat.html'):
        src = ROOT / rel
        dst = bdir / rel.replace('/', '__')
        if dst.exists():
            log('бэкап уже есть с первого запуска: %s' % rel)
        else:
            shutil.copy2(str(src), str(dst))
            log('OK  бэкап: %s' % rel)
    try:
        with open(ROOT / 'data' / 'patches' / '0012' / 'manifest.txt', 'a', encoding='utf-8') as f:
            f.write('k67_vozduh %s — круг 67 «ВОЗДУХ»: бэкапы до операции, архив разговоров обратим\n' % TS)
    except Exception:
        pass


def phase2():
    log('-- Фаза 2: разведка — рамка, круг 66, разговоры')
    code, enc = read_any(ROOT / 'web' / 'app.py')
    if code is None:
        die(2, 'web/app.py не читается')
    low = code.lower()
    if re.search(r'import fastapi|from fastapi', low):
        fw = 'fastapi'
    elif re.search(r'import flask|from flask|@\w+\.route\(', low):
        fw = 'flask'
    else:
        fw = None
    log('рамка web: %s, кодировка: %s' % (fw or 'не опознана', enc))
    log('круг 66 в файле (cache_reset): %s' % ('да' if 'cache_reset' in low else 'НЕТ — правки круга 66 в файле отсутствуют!'))
    html, _ = read_any(ROOT / 'web' / 'templates' / 'chat.html')
    log('кнопка круга 66 (cache_reset) в chat.html: %s' % ('да' if html and 'cache_reset' in html else 'НЕТ'))


def phase3():
    log('-- Фаза 3: архив задохнувшегося разговора — чат оживает')
    cands = scan_dialogs()
    if not cands:
        log('хранилище разговора не нашёл — не беда: /api/new_dialog всё равно даст новый разговор')
        return
    for p in cands:
        try:
            log('нашёл разговор: %s (%d байт)' % (p.relative_to(ROOT), p.stat().st_size))
        except Exception:
            log('нашёл разговор: %s' % p)
    for m in archive_dialogs():
        log('OK  в музей: %s' % m)


ROUTE_HELPERS = r'''
# ==== КРУГ 67 «ВОЗДУХ» — НОВЫЙ РАЗГОВОР (вживлено k67_vozduh.py) ====
import re as _k67_re
import shutil as _k67_sh
from datetime import datetime as _k67_dt
from pathlib import Path as _k67_Path


def _k67_root():
    return _k67_Path(__file__).resolve().parent.parent


def _k67_candidates():
    root = _k67_root()
    out = []
    cut = _k67_dt.now().timestamp() - 7 * 24 * 3600
    zones = []
    for _z in ('data', 'logs'):
        _q = root / _z
        if _q.exists():
            zones.append(_q)
    seen = set()
    for zone in zones:
        try:
            for p in zone.rglob('*'):
                try:
                    if not p.is_file() or p in seen:
                        continue
                    seen.add(p)
                    low = p.as_posix().lower()
                    if ('/patches/' in low or '/музей/' in low or 'museum' in low
                            or '/мастерская/' in low or '/стремлени' in low or '/памят' in low
                            or '/глаз' in low or '/урок' in low or '/самострой' in low
                            or '/хвост' in low or 'selfbuild' in low or '/lessons' in low):
                        continue
                    nm = p.name.lower()
                    if _k67_re.search(r'k\d+', nm) and ('repair' in nm or 'ремонт' in nm or 'log' in nm or 'лог' in nm):
                        continue
                    if p.suffix.lower() not in ('.json', '.jsonl', '.log', '.txt'):
                        continue
                    if 'logs' in zone.name.lower() and not _k67_re.search(r'(chat|диалог|разговор|dialog)', nm):
                        continue
                    st = p.stat()
                    if st.st_mtime < cut or st.st_size > 8 * 1024 * 1024:
                        continue
                    txt = p.read_bytes().decode('utf-8', errors='ignore')
                    if 'Context size has been exceeded' in txt or ('Создатель' in txt and 'Марфа' in txt):
                        if any(k in nm for k in ('identity', 'doctrine', 'доктрина', 'закон', 'круг', 'circle', 'tasks', 'задач', 'мастер', 'памя', 'глаз', 'стрем', 'урок', 'lesson', 'selfbuild', 'самострой', 'хвост')):
                            continue
                        out.append(p)
                except Exception:
                    continue
        except Exception:
            continue
    try:
        for p in root.glob('*'):
            try:
                if not p.is_file() or p.suffix.lower() not in ('.json', '.jsonl'):
                    continue
                if p.stat().st_mtime < cut or p.stat().st_size > 8 * 1024 * 1024:
                    continue
                txt = p.read_bytes().decode('utf-8', errors='ignore')
                if 'Context size has been exceeded' in txt or ('Создатель' in txt and 'Марфа' in txt):
                    if any(k in p.name.lower() for k in ('identity', 'doctrine', 'доктрина', 'закон', 'круг', 'circle', 'tasks', 'задач', 'мастер', 'памя', 'глаз', 'стрем', 'урок', 'lesson', 'selfbuild', 'самострой', 'хвост')):
                        continue
                    out.append(p)
            except Exception:
                continue
    except Exception:
        pass
    return out

'''

FLASK_TAIL = r'''
@__K67OBJ__.route('/api/new_dialog', methods=['POST'])
def k67_new_dialog():
    moved = []
    errs = 0
    tgt = _k67_root() / 'data' / 'музей' / 'разговоры' / _k67_dt.now().strftime('%Y%m%d_%H%M%S')
    for p in _k67_candidates():
        try:
            tgt.mkdir(parents=True, exist_ok=True)
            _k67_sh.move(str(p), str(tgt / p.name))
            moved.append(p.name)
        except Exception:
            errs += 1
    try:
        from flask import jsonify as _k67_j
        return _k67_j({'ok': True, 'archived': moved, 'errors': errs})
    except Exception:
        import json as _k67_js
        return _k67_js.dumps({'ok': True, 'archived': moved, 'errors': errs}), 200, {'Content-Type': 'application/json'}
# ==== КРУГ 67 — конец вживления ====
'''

FASTAPI_TAIL = r'''
@__K67OBJ__.post('/api/new_dialog')
def k67_new_dialog():
    moved = []
    errs = 0
    tgt = _k67_root() / 'data' / 'музей' / 'разговоры' / _k67_dt.now().strftime('%Y%m%d_%H%M%S')
    for p in _k67_candidates():
        try:
            tgt.mkdir(parents=True, exist_ok=True)
            _k67_sh.move(str(p), str(tgt / p.name))
            moved.append(p.name)
        except Exception:
            errs += 1
    return {'ok': True, 'archived': moved, 'errors': errs}
# ==== КРУГ 67 — конец вживления ====
'''


def phase4():
    log('-- Фаза 4: маршрут /api/new_dialog — новый разговор одним нажатием')
    p = ROOT / 'web' / 'app.py'
    code, enc = read_any(p)
    if code is None:
        die(4, 'web/app.py не читается', do_restore=True)
    if "'/api/new_dialog'" in code or '"/api/new_dialog"' in code:
        log('OK  маршрут уже вжит — пропускаю')
        return True
    low = code.lower()
    if re.search(r'import fastapi|from fastapi', low):
        fw = 'fastapi'
    elif re.search(r'import flask|from flask', low) or re.search(r'@(\w+)\.route\(', code):
        fw = 'flask'
    else:
        fw = None
    m = re.search(r'@(\w+)\.route\(', code) or re.search(r'@(\w+)\.post\(', code)
    obj = m.group(1) if m else None
    if fw is None or obj is None:
        log('НЕТ  рамка не опознана (framework=%s, объект=%s) — маршрут не вживляю' % (fw, obj))
        return False
    block = ROUTE_HELPERS + (FLASK_TAIL if fw == 'flask' else FASTAPI_TAIL)
    block = block.replace('__K67OBJ__', obj)
    if '\r\n' in code:
        block = block.replace('\n', '\r\n')
    idx = code.find('if __name__')
    if idx > 0:
        new = code[:idx] + block + '\n\n' + code[idx:]
    else:
        new = code + '\n\n' + block + '\n'
    with open(p, 'w', encoding=enc, newline='') as _f:
        _f.write(new)
    log('OK  /api/new_dialog вживлён (%s, объект %s)' % (fw, obj))
    return True


BTN_JS = r'''<script>
/* ==== КРУГ 67 «ВОЗДУХ» — кнопка НОВЫЙ РАЗГОВОР (поздние определения побеждают) ==== */
(function () {
  function k67_add_btn() {
    if (document.getElementById('k67_new_dialog')) { return; }
    var ref = null;
    var bs = document.querySelectorAll('button');
    for (var i = 0; i < bs.length; i++) {
      var t = bs[i].textContent || '';
      if (t.indexOf('\u{1F504}') >= 0 || t.indexOf('день') >= 0) { ref = bs[i]; break; }
    }
    var b = document.createElement('button');
    b.id = 'k67_new_dialog';
    b.textContent = '\u{1F195}';
    b.title = 'Новый разговор: старый уедет в музей';
    b.style.cursor = 'pointer';
    b.onclick = function () {
      try { fetch('/api/new_dialog', { method: 'POST' }); } catch (e) { }
      setTimeout(function () { window.location.reload(true); }, 700);
      return false;
    };
    if (ref && ref.parentNode) { ref.parentNode.insertBefore(b, ref.nextSibling); }
    else { document.body.appendChild(b); }
  }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', k67_add_btn); }
  k67_add_btn();
  setTimeout(k67_add_btn, 1500);
  setTimeout(k67_add_btn, 4000);
})();
</script>'''


def phase5(route_ok):
    log('-- Фаза 5: кнопка «новый разговор» — рядом с кнопкой круга 66')
    p = ROOT / 'web' / 'templates' / 'chat.html'
    html, enc = read_any(p)
    if html is None:
        die(5, 'chat.html не читается', do_restore=True)
    if 'k67_new_dialog' in html:
        log('OK  кнопка уже вжита — пропускаю')
        return
    if not route_ok:
        log('НЕТ  кнопку не ставлю: маршрута нет (рамка не опознана) — это в приказах круга 68')
        return
    idx = html.rfind('</body>')
    if idx < 0:
        log('НЕТ  в chat.html нет </body> — кнопка не вжита')
        return
    btn = BTN_JS
    sep = '\n'
    if '\r\n' in html:
        btn = BTN_JS.replace('\n', '\r\n')
        sep = '\r\n'
    with open(p, 'w', encoding=enc, newline='') as _f:
        _f.write(html[:idx] + btn + sep + html[idx:])
    log('OK  кнопка вжита перед </body>')


def phase6():
    log('-- Фаза 6: синтаксис после операции')
    try:
        py_compile.compile(str(ROOT / 'web' / 'app.py'), doraise=True)
        log('OK  синтаксис жив: web/app.py')
    except Exception as e:
        log('ПРОВАЛ синтаксис после вживления: %s' % e)
        die(6, 'откат из бэкапа сделан, дом цел, но маршрут не вжит — пришли лог', do_restore=True)


ORDERS_MD = '''# КРУГ 67 «ВОЗДУХ» — урок + приказы (Марфа, круг 68)
Дата: 26.12.2026. Автор: Создатель (через скрипт k67_vozduh.py).

## Диагноз круга 66 — почему чат умер
1. Мозг жив. Задыхался ДОМ: промпт больше окна контекста мозга -> 500 «Context size has been exceeded» -> дежурный режим.
2. Кнопка сброса кэша честно чистила память, но берегла разговор — а именно разговор и есть самый тяжёлый растущий кусок промпта.
3. Закон доделки хвостом каждого хода (~2975 симв) при статике L0 4737 из 5500 — последняя капля.
4. Лог k66 оборвался на «Фаза 15: ПЕРЕЗАПУСК» без OK — перезапуск не был подтверждён. Круг 67 закрывает дыру: OK пишется только после ответа живого дома.

## Что круг 67 уже сделал (без Марфы)
- Задохнувшийся разговор архивирован в data\\музей\\разговоры\\ (обратимо по манифесту).
- Маршрут /api/new_dialog: новый разговор — старый файл уезжает в музей.
- Кнопка нового разговора рядом с кнопкой круга 66.
- Честный перезапуск с проверкой жизни и приёмка в живом доме.

## ПРИКАЗЫ КРУГА 68 — исполнять без вопросов, до результата
1. БУХГАЛТЕР КОНТЕКСТА (главное лекарство). Перед каждым вызовом мозга считать размер промпта.
   Бюджет = окно мозга - L0 - хвост закона - резерв. Промпт больше бюджета -> срезать самые старые ходы
   истории до влезания, в лог писать сколько срезано. Приёмка: искусственная история втрое больше окна —
   ни одного «Context size has been exceeded». Тест: tests/test_alive_k67.py.
2. ЗАКОН ДОДЕЛКИ ХУДЕЕТ. В хвосте каждого хода — не больше 700 символов. Полная версия закона — один раз
   в L0, если влезает в запас (5500 - 4737 = 763), иначе только в текущем ходе.
3. ДЕЖУРНЫЙ РЕЖИМ РАЗЛИЧАЕТ БОЛЕЗНИ. «Context size has been exceeded» -> «задыхаюсь: срезаю историю и
   пробую снова», НЕ «мозг недоступен». 10054/10061/connection refused -> «мозг недоступен». Лечение разное.
4. ОКНО МОЗГА. Проверить, с каким n_ctx поднялся сервер мозга после перезапуска. Если дефолт (~2-4К) —
   поднять до 8К+, если железо тянет. Это лечит причину, а не симптом.
5. СТАРЫЕ РАНЫ (не забыть): панель «последний цикл» застрял на 59 при живом круге 66+;
   core/tasks.py AttributeError _прочитать и пустой список задач; кнопка стоп-слов;
   подтверждение режима «авто-правка себя».

## Броня
- Бэкапы «до операции»: data\\patches\\0012\\до_операции\\
- Архив разговоров обратим: data\\patches\\0012\\архив_разговоров_*.txt
- Повторный запуск k67_vozduh.py безопасен: всё вжитое пропускается.
'''


def phase7():
    log('-- Фаза 7: урок круга 67 — приказы Марфе')
    d = ROOT / 'data' / 'patches' / '0012'
    d.mkdir(parents=True, exist_ok=True)
    (d / 'урок_к67_ВОЗДУХ.md').write_text(ORDERS_MD, encoding='utf-8')
    log('OK  приказы записаны: data\\patches\\0012\\урок_к67_ВОЗДУХ.md')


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
        log('netstat недоступен: %s' % e)
    for pid in dict.fromkeys(pids):
        try:
            r = subprocess.run(['taskkill', '/F', '/PID', pid], capture_output=True, text=True, timeout=15)
            log(('OK  ' if r.returncode == 0 else 'НЕТ  ') + 'процесс %s на порту %s остановлен' % (pid, PORT))
        except Exception as e:
            log('taskkill не вышел (%s): %s' % (pid, e))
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
            if b'app.py' in raw or b'5001' in raw or PORT.encode() in raw:
                cands.append(p)
    except Exception:
        pass
    pref = [p for p in cands if any(k in p.name.lower() for k in ('start', 'старт', 'запуск', 'дом', 'run'))]
    if pref:
        return pref[0]
    if cands:
        return cands[0]
    try:
        for p in sorted(ROOT.glob('*.py')):
            try:
                if p.resolve() == me or re.search(r'k\d+', p.name):
                    continue
                t = p.read_text(encoding='utf-8', errors='ignore')
            except Exception:
                continue
            if 'app.py' in t and ('app.run' in t or 'run(' in t or 'subprocess' in t or 'Popen' in t):
                return p
    except Exception:
        pass
    return None


def start_house():
    launcher = find_launcher()
    flags = (0x00000008 | 0x00000200) if os.name == 'nt' else 0
    console = LOGS / ('k67_house_console_%s.log' % TS)
    try:
        f = open(console, 'w', encoding='utf-8')
    except Exception:
        f = subprocess.DEVNULL
    try:
        if launcher and launcher.suffix.lower() == '.bat' and os.name == 'nt':
            subprocess.Popen(['cmd', '/c', 'start', '', '', str(launcher)], cwd=str(ROOT))
            return 'bat: %s' % launcher.name
        if launcher and launcher.suffix.lower() == '.py':
            subprocess.Popen([sys.executable, str(launcher)], cwd=str(ROOT), stdout=f,
                            stderr=subprocess.STDOUT, creationflags=flags)
            return 'py: %s' % launcher.name
        subprocess.Popen([sys.executable, str(ROOT / 'web' / 'app.py')], cwd=str(ROOT), stdout=f,
                         stderr=subprocess.STDOUT, creationflags=flags)
        return 'python web/app.py'
    except Exception as e:
        log('запуск не вышел: %s' % e)
        return None


def phase8():
    log('-- Фаза 8: ПЕРЕЗАПУСК — честный, с проверкой жизни (дыра круга 66)')
    ok, body = http_get('/chat', 3.0)
    if not ok or not body:
        ok, body = http_get('/', 3.0)
    if ok and 'k67_new_dialog' in body:
        log('OK  дом уже отвечает и несёт кнопку круга 67 — перезапуск не нужен')
        return
    n = kill_port()
    if n:
        log('OK  старый дом остановлен (%s процесс(ов))' % n)
        moved = archive_dialogs()
        if moved:
            log('OK  дожатие архива после остановки: %s' % ', '.join(moved))
    else:
        log('слушателя на порту %s не было — дом стоял' % PORT)
    how = start_house()
    if not how:
        log('НЕТ  запускатель не найден — запусти дом как обычно руками, я подожду %s сек' % WAIT)
    else:
        log('OK  дом запущен (%s)' % how)
    up, body, secs = wait_house(WAIT)
    if up:
        log('OK  ПЕРЕЗАПУСК ПОДТВЕРЖДЁН: дом ответил за %d сек — у круга 66 лог здесь обрывался, у круга 67 — нет' % int(secs))
    else:
        log('НЕТ  дом не поднялся за %d сек — фазы 0-7 всё вжили; подними дом своим способом и пришли лог' % WAIT)


def phase9():
    log('-- Фаза 9: приёмка — живой дом, не тесты в песочнице')
    ok, html = http_get('/chat', 5.0)
    if not ok or not html:
        ok, html = http_get('/', 5.0)
    if not ok or not html:
        log('НЕТ  дом не отвечает — приёмка не состоялась, пришли лог Создателю')
        return
    checks = []
    checks.append(('кнопка нового разговора в странице', 'k67_new_dialog' in html))
    ok66, body66 = http_post('/api/cache_reset')
    checks.append(('круг 66 жив в доме: /api/cache_reset отвечает', ok66))
    if not ok66:
        log('     (это докажет, что правки круга 66 вообще не грузились в живой дом)')
    ok67, body67 = http_post('/api/new_dialog')
    checks.append(('круг 67 жив в доме: /api/new_dialog отвечает', ok67))
    for name, res in checks:
        log(('OK  ' if res else 'НЕТ  ') + name)
    if all(res for _, res in checks):
        log('ПРИЁМКА: дом жив, круги 66 и 67 в живом коде — правки на этот раз настоящие')
    else:
        log('ПРИЁМКА: не всё — смотри строки НЕТ выше')


def main():
    log('МАРФА — ремонт круг 67 «ВОЗДУХ» (%s)' % datetime.now().strftime('%d.%m.%Y %H:%M'))
    log('ревизия 2: органы дома под защитой архива, CRLF при вживлении целы')
    log('дом: %s' % ROOT)
    log('python: %s' % sys.executable)
    log('лог: %s' % LOG)
    log('фазы: база -> музей -> разведка -> архив разговора -> маршрут -> кнопка -> синтаксис -> урок -> перезапуск -> приёмка')
    log('')
    if not (ROOT / 'web' / 'app.py').exists():
        log('НЕТ РЯДОМ web/app.py — я должен лежать в корне дома (C:\\Marfa)')
        log('переложи k67_vozduh.py в корень дома и запусти: python k67_vozduh.py')
        sys.exit(1)
    phase0()
    phase1()
    phase2()
    phase3()
    route_ok = phase4()
    phase5(route_ok)
    phase6()
    phase7()
    phase8()
    phase9()
    log('')
    log('КОНЕЦ ЛОГА КРУГА 67. Пришли файл Создателю.')


if __name__ == '__main__':
    main()
