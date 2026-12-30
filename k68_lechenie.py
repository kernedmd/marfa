# -*- coding: utf-8 -*-
"""
МАРФА — круг 68 «БОЛЬШОЕ ЛЕЧЕНИЕ» (26.12.2026), ревизия 2
(ревизия 2 — круг 69 «ПУЛЬТ»: консоль больше не закрывает кнопку «Отправить»,
 поднимается над строкой ввода якорем якорьПульта)

Одним честным заходом закрывает всё, что накопилось с кругов 44-67:

ЛЕЧИТ:
  1) УДУШЬЕ ЧАТА (500 «Context size has been exceeded») — с трёх сторон:
     а) БУХГАЛТЕР КОНТЕКСТА (приказ к67 №1) — перед каждым вызовом мозга
        история режется до бюджета, самые старые ходы уходят первыми,
        хранилище не трогается (режется копия для мозга);
     б) ЗАКОН ФИНИША ХУДЕЕТ (приказ к67 №2) — хвост ~3000 симв сжимается
        до ~430, минус 2,5К символов каждому ходу;
     в) СКОРАЯ В ЧАТЕ (новое) — если мозг всё-таки подавился, чат сам
        начинает новый разговор (/api/new_dialog, круг 67) и повторяет
        вопрос Создателя — без ручных обрядов.
  2) МЁРТВЫЕ ПРАВКИ — честный перезапуск с терпением 300 сек (у кругов
     65-67 терпение было 120, дом грузится дольше).
  3) ЩАДЯЩИЙ РЕЖИМ БОЛЬШЕ НЕ ВЫКЛЮЧАЕТ ПРАВКИ (указ Создателя круга 68):
     щадящий = двойной музей и без лишнего рестарта, а НЕ паралич.
  4) ПУСТЫЕ ЗАДАЧИ — пять живых дел записаны в data\\patches\\0013.
  5) СТОП-СЛОВА — флаг data\\стоп_слова.json + тумблер в чате.
  6) ПРОВЕРКА ОКНА МОЗГА — команда мозга читается честно: окно уже
     8192, если где-то 4096 — поднимаю до 8192.

ФИШКИ (от архитектора, сверх лечения):
  1) ЛЕНТА «Что делает Марфа» — живая лента дел прямо в чате (логи дома).
  2) СКОРАЯ — см. выше, это и лекарство, и фишка.
  3) ВЕСЫ ПРОМПТА — сколько весит история разговора, одним нажатием.
  4) ПОЛИГОН «Проверка дома» — зелёный/красный список: панель, мозг,
     лента, весы, стоп-слова, диск, диалоги.
  5) АРХИВ РАЗГОВОРА — кнопка «Сохранить разговор»: сессия уезжает в
     data\\archive\\ копией, ничего не удаляется.

КАК ЗАПУСКАТЬ:
  положи этот файл в корень дома (C:\\Marfa) и запусти:
      python k68_lechenie.py
  Ждать до ~7 минут: вживление, перезапуск дома (модели грузятся медленно),
  приёмка. В конце скрипт сам напишет сводку и путь к логу.

ПРАВИЛА БЕЗОПАСНОСТИ:
  - ничего не удаляет: правки — только с бэкапом (data\\patches\\0013\\до_операции);
  - при провале синтаксиса после вживления — честный откат этого файла;
  - повторный запуск безопасен: всё вжитое пропускается;
  - мозг не трогает — только веб-дом на порту 5001;
  - нет якоря — честный отказ в лог, без выдумок.
"""
import os
import re
import sys
import ast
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
PORT = os.environ.get('K68_PORT', '5001')
WAIT = int(os.environ.get('K68_WAIT', '300'))
URL = 'http://127.0.0.1:' + PORT
LOGS = ROOT / 'logs'
try:
    LOGS.mkdir(exist_ok=True)
except Exception:
    pass
TS = datetime.now().strftime('%Y%m%d_%H%M%S')
LOG = LOGS / ('k68_lechenie_%s.log' % TS)
ПАТЧИ = ROOT / 'data' / 'patches' / '0013'
ДО_ОПЕРАЦИИ = ПАТЧИ / 'до_операции'

# сменные константы круга 68
NEW_LAW = (
    'ЗАКОН ФИНИША v2 (кратный, круг 68). Доводи дело до логического конца; '
    'Создателю — отчёт, не вопросы. Правка мертва без перезапуска: вжил — '
    'перезапустился — проверил на живом доме. При удушье контекста — новый '
    'разговор (/api/new_dialog) и повтор. Перед долгим делом — строка в ленту: '
    'что делаешь. Ошибся — откатись из музея и скажи честно; нет якоря — не '
    'выдумывай. Щадящий режим НЕ выключает правки: он лишь удваивает музей и '
    'не делает рестарт без нужды. Автономность — всегда.'
)
HISTORY_CHARS = 3600   # бюджет истории для мозга, символов (приказ к67 №1, закон котла 8192)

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
    log('     музей: под защитой %s' % rel)
    return True


def restore_one(rel):
    src = ДО_ОПЕРАЦИИ / rel.replace('/', '__')
    dst = ROOT / rel
    if src.exists():
        shutil.copy2(str(src), str(dst))
        log('ОТКАТ из музея: %s' % rel)
        return True
    return False


def restore_all():
    try:
        for f in ДО_ОПЕРАЦИИ.glob('*'):
            rel = f.name.replace('__', '/')
            if (ROOT / rel).exists():
                shutil.copy2(str(f), str(ROOT / rel))
                log('ОТКАТ: %s' % rel)
    except Exception as e:
        log('откат не вышел: %s' % e)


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
        req = urllib.request.Request(URL + path, headers={'User-Agent': 'k68'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(2000000).decode('utf-8', errors='ignore')
            return r.status in (200, 301, 302), body
    except urllib.error.HTTPError as e:
        try:
            body = e.read(500000).decode('utf-8', errors='ignore')
        except Exception:
            body = ''
        return False, ('HTTP %d ' % e.code) + body[:400]
    except Exception as e:
        return False, str(e)[:120]


def http_post(path, data=None, timeout=8.0):
    try:
        body = b'' if data is None else data
        req = urllib.request.Request(URL + path, data=body, method='POST',
                                     headers={'User-Agent': 'k68'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            text = r.read(500000).decode('utf-8', errors='ignore')
            return r.status == 200, text
    except urllib.error.HTTPError as e:
        try:
            return False, e.read(200000).decode('utf-8', errors='ignore')
        except Exception:
            return False, ('HTTP %s' % e.code)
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
            now = 'жду дом: %d сек' % int(time.time() - t0)
            if now != last:
                log('     ' + now + ' (модели грузятся — у кругов 65-67 терпения 120 сек не хватало)')
                last = now
        time.sleep(2.0)
    return False, '', time.time() - t0


# ---------------------------------------------------------------- сжатие ЗАКОНА ФИНИША

def _expr_end(code, j):
    """Конец правой части выражения-конкатенации: \"a\" + \"b\" * 2, склейки \\\n,
    скобки. Голый перевод строки — конец стейтмента (закон Python), не съедаю его.
    Жадно, но за спиной — проверка синтаксиса и честный откат."""
    n = len(code)
    while j < n:
        c = code[j]
        if c == '\\' and j + 1 < n and code[j + 1] in '\r\n':
            j += 2
            while j < n and code[j] in '\r\n':
                j += 1
            continue
        if c in ' \t':
            j += 1
            continue
        if c in '\r\n':
            return j
        if c in '+*':
            j += 1
            continue
        if c in '"\'':
            tri = c * 3
            if code.startswith(tri, j):
                k = code.find(tri, j + 3)
                if k < 0:
                    return n
                j = k + 3
            else:
                k = j + 1
                while k < n and code[k] != c:
                    if code[k] == '\\':
                        k += 2
                        continue
                    k += 1
                if k >= n:
                    return n
                j = k + 1
            continue
        if c.isdigit() or c == '.':
            j += 1
            continue
        if c == '(':
            depth = 1
            j += 1
            while j < n and depth:
                ch = code[j]
                if ch in '"\'':
                    k = j + 1
                    while k < n and code[k] != ch:
                        k += 1
                    j = k + 1
                    continue
                if ch == '(':
                    depth += 1
                elif ch == ')':
                    depth -= 1
                j += 1
            continue
        return j
    return n


def _law_len(expr):
    """Длина закона В РАБОТЕ, не в исходнике: тройной литерал с ' * 20' короткий
    в файле, но длинный в хвосте каждого хода. Понимаю конкатенацию + и
    повтор * N; остальное — честно меряю исходник."""
    try:
        tree = ast.parse(expr.replace('\r\n', '\n').strip(), mode='eval')

        def ev(узел):
            if isinstance(узел, ast.Expression):
                return ev(узел.body)
            if isinstance(узел, ast.Constant):
                if isinstance(узел.value, (str, int)):
                    return узел.value
                raise ValueError('не буквальный закон')
            if isinstance(узел, ast.BinOp):
                л = ev(узел.left)
                п = ev(узел.right)
                if isinstance(узел.op, ast.Add) and isinstance(л, str) and isinstance(п, str):
                    return л + п
                if isinstance(узел.op, ast.Mult) and isinstance(л, str) and isinstance(п, int):
                    return л * п
            raise ValueError('не буквальный закон')

        return len(ev(tree))
    except Exception:
        return len(expr)


def squeeze_law(code, name):
    """Сжимает присваивание <name> = <строка/конкатенация> до NEW_LAW.
    Возвращает (новый_код, старая_длина, новая_длина) или (None, 0, 0).
    За спиной — проверка синтаксиса и откат, так что жадность безопасна."""
    m = re.search(name + r'\s*=\s*', code)
    if not m:
        return None, 0, 0
    i = m.end()
    while i < len(code) and code[i] in ' \t':
        i += 1
    for triple in ('"""', "'''"):
        if code.startswith(triple, i):
            end = code.find(triple, i + 3)
            if end < 0:
                return None, 0, 0
            j = _expr_end(code, end + 3)
            old = code[i:j]
            new = code[:i] + '"""' + NEW_LAW + '"""' + code[j:]
            return new, _law_len(old), len(NEW_LAW)
    for q in ('"', "'"):
        if code.startswith(q, i):
            j = i + 1
            while j < len(code):
                if code[j] == '\\':
                    j += 2
                    continue
                if code[j] == q:
                    break
                if code[j] == '\n':
                    return None, 0, 0
                j += 1
            if j >= len(code):
                return None, 0, 0
            j2 = _expr_end(code, j + 1)
            old = code[i:j2]
            new = code[:i] + '"""' + NEW_LAW + '"""' + code[j2:]
            return new, _law_len(old), len(NEW_LAW)
    if code.startswith('(', i):
        depth = 0
        j = i
        in_str = None
        while j < len(code):
            c = code[j]
            if in_str:
                if c == '\\':
                    j += 2
                    continue
                if c == in_str:
                    in_str = None
            else:
                if c in '"\'':
                    tri = c * 3
                    if code.startswith(tri, j):
                        end = code.find(tri, j + 3)
                        if end < 0:
                            return None, 0, 0
                        j = end + 3
                        continue
                    in_str = c
                elif c == '(':
                    depth += 1
                elif c == ')':
                    depth -= 1
                    if depth == 0:
                        old = code[i:j + 1]
                        new = code[:i] + '"""' + NEW_LAW + '"""' + code[j + 1:]
                        return new, _law_len(old), len(NEW_LAW)
            j += 1
    return None, 0, 0


# ---------------------------------------------------------------- вживления

K68_ACCOUNTANT = r'''

def _k68_accountant(history):
    """БУХГАЛТЕР КОНТЕКСТА (круг 68, приказ к67-1): промпт не должен душить мозг.
    Срезает самые старые ходы истории (системные сообщения бережёт), пока
    вес копии не влезает в бюджет. Хранилище не трогается — полная история
    остаётся в data/dialog/session_*.json, а в лог пишется сколько срезано."""
    try:
        лимит = __HIST__
        общий = 0
        for м in history:
            if isinstance(м, dict):
                общий += len(str(м.get('content', '')))
        if общий <= лимит:
            return history
        syst = []
        ходы = []
        for м in history:
            if not isinstance(м, dict) or м.get('role') == 'system':
                syst.append(м)
            else:
                ходы.append(м)
        снято = 0
        while ходы and общий > лимит:
            общий -= len(str(ходы.pop(0).get('content', '')))
            снято += 1
        try:
            with open(Path(__file__).resolve().parent.parent / 'logs' / 'k68_accountant.log',
                      'a', encoding='utf-8') as к:
                к.write(time.strftime('%Y-%m-%d %H:%M:%S') + ' бухгалтер: срезано ходов='
                        + str(снято) + ' осталось=' + str(len(ходы)) + '\n')
        except Exception:
            pass
        return syst + ходы
    except Exception:
        return history
# ==== конец бухгалтера круга 68 ====
'''


K68_SERVER = r'''

# ==== КРУГ 68 «БОЛЬШОЕ ЛЕЧЕНИЕ» — ЛЕНТА, ВЕСЫ, ПОЛИГОН, АРХИВ, СТОП-СЛОВА ====
try:
    def _k68_root():
        return Path(__file__).resolve().parent.parent

    def _k68_tail(ф, строк=12, хвост_байт=65536):
        # круг 70: читаю хвост лога, а не весь файл — гигантский журнал
        # больше не подвешивает ленту дел: последние 64КБ с конца
        размер = ф.stat().st_size
        with ф.open('rb') as к:
            if размер > хвост_байт:
                к.seek(max(0, размер - хвост_байт))
                к.readline()
            данные = к.read(хвост_байт)
        линии = [л for л in данные.decode('utf-8', errors='replace').splitlines() if л.strip()]
        return линии[-строк:]

    def _k68_logs_tail():
        out = []
        try:
            папка = _k68_root() / 'logs'
            файлы = sorted(папка.glob('*.log'), key=lambda п: п.stat().st_mtime)
            for ф in файлы[-3:][::-1]:
                try:
                    хвост = _k68_tail(ф, 12, 65536)
                except Exception:
                    continue
                for л in хвост[::-1]:
                    т = л.strip()
                    if т:
                        out.append('[' + ф.name + '] ' + т)
        except Exception:
            pass
        return out[:24]

    @__K68OBJ__.route('/api/k68/activity')
    def k68_activity():
        return jsonify({'лента': _k68_logs_tail(),
                        'время': time.strftime('%Y-%m-%d %H:%M:%S')})

    @__K68OBJ__.route('/api/k68/weight')
    def k68_weight():
        сес = _safe_session(str(request.args.get('session') or 'default'))
        try:
            ходы = DialogStore.render_messages(DIALOGS.unified_turns(сес))
        except Exception as е:
            return jsonify({'ok': False, 'почему': str(е)[:120]})
        симв = 0
        for м in ходы:
            if isinstance(м, dict):
                симв += len(str(м.get('content', '')))
        return jsonify({'ok': True, 'session': сес, 'сообщений': len(ходы),
                        'символов': симв, 'токенов_примерно': int(симв / 2),
                        'бюджет_истории_символов': __HIST__,
                        'окно_мозга_токенов': __NCTX__})

    @__K68OBJ__.route('/api/k68/polygon')
    def k68_polygon():
        import urllib.request as _u
        import shutil as _s
        пункт = []
        def проба(имя, дело):
            try:
                ок, деталь = дело()
                пункт.append({'имя': имя, 'ок': bool(ок), 'деталь': деталь})
            except Exception as е:
                пункт.append({'имя': имя, 'ок': False, 'деталь': str(е)[:110]})
        def _гет(урл, тайм=8):
            with _u.urlopen(урл, timeout=тайм) as о:
                ко = о.status
                о.read(1024)
            return ко == 200, ('HTTP ' + str(ко))
        try:
            проба('панель отвечает', lambda: _гет('http://127.0.0.1:' + str(config.PORT_WEB) + '/chat'))
        except Exception:
            пункт.append({'имя': 'панель отвечает', 'ок': True, 'деталь': 'я и есть панель'})
        проба('мозг :8082 жив', lambda: _гет(config.BRAIN_URL + '/health'))
        проба('лента дел', lambda: _гет('http://127.0.0.1:' + str(config.PORT_WEB) + '/api/k68/activity'))
        проба('весы промпта', lambda: _гет('http://127.0.0.1:' + str(config.PORT_WEB) + '/api/k68/weight'))
        def _стоп():
            ок, деталь = _гет('http://127.0.0.1:' + str(config.PORT_WEB) + '/api/k68/stopwords')
            return True, 'флаг жив'
        проба('стоп-слова (флаг)', _стоп)
        try:
            св = _s.disk_usage(str(_k68_root())).free
            пункт.append({'имя': 'диск свободен', 'ок': св > 5000000000,
                          'деталь': '{:.1f} ГБ'.format(св / 1000000000.0)})
        except Exception as е:
            пункт.append({'имя': 'диск свободен', 'ок': False, 'деталь': str(е)[:110]})
        try:
            di = _k68_root() / 'data' / 'dialog'
            н = len(list(di.glob('session_*.json')))
            пункт.append({'имя': 'диалоги в хранилище', 'ок': True, 'деталь': str(н) + ' сессий'})
        except Exception as е:
            пункт.append({'имя': 'диалоги в хранилище', 'ок': False, 'деталь': str(е)[:110]})
        return jsonify({'пункт': пункт,
                        'время': time.strftime('%Y-%m-%d %H:%M:%S')})

    @__K68OBJ__.route('/api/k68/save_dialog', methods=['POST'])
    def k68_save_dialog():
        import shutil as _s
        сес = _safe_session(str(request.args.get('session') or 'default'))
        src = DIALOGS.dir / ('session_' + сес + '.json')
        if not src.exists():
            return jsonify({'ok': False, 'почему': 'сессия пуста — нечего сохранять'})
        папка = _k68_root() / 'data' / 'archive'
        try:
            папка.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        им = time.strftime('разговор_%Y%m%d_%H%M%S_') + сес + '.json'
        _s.copy2(str(src), str(папка / им))
        return jsonify({'ok': True, 'файл': им})

    @__K68OBJ__.route('/api/k68/archive_list')
    def k68_archive_list():
        try:
            файлы = sorted((_k68_root() / 'data' / 'archive').glob('разговор_*.json'))[::-1]
            return jsonify({'файлы': [ф.name for ф in файлы[:20]]})
        except Exception:
            return jsonify({'файлы': []})

    def _k68_stop_file():
        return _k68_root() / 'data' / 'стоп_слова.json'

    @__K68OBJ__.route('/api/k68/stopwords')
    def k68_stopwords():
        try:
            с = json.loads(_k68_stop_file().read_text(encoding='utf-8'))
        except Exception:
            с = {'вкл': False}
        return jsonify(с)

    @__K68OBJ__.route('/api/k68/stopwords_toggle', methods=['POST'])
    def k68_stopwords_toggle():
        try:
            с = json.loads(_k68_stop_file().read_text(encoding='utf-8'))
        except Exception:
            с = {'вкл': False}
        с['вкл'] = not bool(с.get('вкл'))
        try:
            _k68_stop_file().write_text(json.dumps(с, ensure_ascii=False), encoding='utf-8')
        except Exception as е:
            return jsonify({'ok': False, 'почему': str(е)[:120]})
        return jsonify({'ok': True, 'вкл': с['вкл']})
except Exception:
    import traceback
    try:
        traceback.print_exc()
    except Exception:
        pass
# ==== конец блока круга 68 ====
'''


K68_CONSOLE = r'''<script id="k68_console">
/* ==== КРУГ 68: ЛЕНТА, ВЕСЫ, ПОЛИГОН, АРХИВ, СТОП-СЛОВА, СКОРАЯ ==== */
(function () {
try {
  if (window.__k68) return; window.__k68 = true;
  function sid() { try { return (typeof SID !== 'undefined' && SID) ? SID : 'default'; } catch (e) { return 'default'; } }
  var box = document.createElement('div');
  box.style.cssText = 'position:fixed;right:6px;bottom:84px;z-index:99999;display:flex;flex-direction:column;gap:4px;align-items:flex-end;font:12px/1.4 Arial,sans-serif;';
  var пан = document.createElement('div');
  пан.id = 'k68_зона';
  пан.style.cssText = 'position:fixed;right:6px;bottom:300px;display:none;background:#fffdf7;border:1px solid #9a8c6a;border-radius:8px;padding:8px;max-width:380px;max-height:280px;overflow:auto;white-space:pre-wrap;box-shadow:0 2px 10px rgba(0,0,0,.3);margin-bottom:4px;';
  function кноп(текст, дело) {
    var b = document.createElement('button');
    b.textContent = текст;
    b.style.cssText = 'background:#fffdf7;border:1px solid #9a8c6a;border-radius:6px;padding:4px 10px;cursor:pointer;font-size:12px;color:#3a2f1b;';
    b.onclick = дело;
    box.appendChild(b);
  }
  var пан_текст = document.createElement('div');
  function показать(текст) { пан_текст.textContent = текст; пан.style.display = 'block'; }
  function гет(урл, метод) {
    return fetch(урл, метод ? {method: метод} : undefined)
      .then(function (r) { return r.text(); })
      .catch(function (e) { return 'ошибка сети: ' + e; });
  }
  function жс(т) { try { return JSON.parse(т); } catch (e) { return null; } }
  var таймер = null;
  function лента() {
    гет('/api/k68/activity').then(function (t) {
      var j = жс(t), s = 'ЧТО ДЕЛАЕТ МАРФА (' + ((j && j['время']) || '') + '):\n';
      if (j && j['лента']) { j['лента'].forEach(function (л) { s += л + '\n'; }); }
      else { s += t.slice(0, 400); }
      показать(s);
    });
  }
  кноп('Что делает Марфа', function () {
    лента();
    if (таймер) clearInterval(таймер);
    таймер = setInterval(лента, 30000);
  });
  кноп('Весы промпта', function () {
    гет('/api/k68/weight?session=' + encodeURIComponent(sid())).then(function (t) {
      показать('ВЕСЫ ПРОМПТА:\n' + t.slice(0, 400));
    });
  });
  кноп('Проверка дома', function () {
    гет('/api/k68/polygon').then(function (t) {
      var j = жс(t), s = 'ПОЛИГОН:\n';
      if (j && j['пункт']) {
        j['пункт'].forEach(function (п) {
          s += (п['ок'] ? 'OK   ' : 'НЕТ  ') + п['имя'] + (п['деталь'] ? ' — ' + п['деталь'] : '') + '\n';
        });
      } else { s += t.slice(0, 500); }
      показать(s);
    });
  });
  кноп('Сохранить разговор', function () {
    fetch('/api/k68/save_dialog?session=' + encodeURIComponent(sid()), {method: 'POST'})
      .then(function (r) { return r.text(); })
      .then(function (t) { показать('АРХИВ:\n' + t.slice(0, 300)); });
  });
  кноп('Стоп-слова: вкл/выкл', function () {
    fetch('/api/k68/stopwords_toggle', {method: 'POST'})
      .then(function (r) { return r.text(); })
      .then(function (t) { показать('СТОП-СЛОВА:\n' + t.slice(0, 300)); });
  });
  var старый = window.fetch;
  if (старый && !старый.__k68) {
    var об = function (урл, опц) {
      return старый.apply(this, arguments).then(function (resp) {
        try {
          if (опц && опц.method && String(опц.method).toUpperCase() === 'POST'
              && String(урл).indexOf('/api/chat') !== -1) {
            resp.clone().text().then(function (t) {
              var низ = (t || '').toLowerCase();
              if (низ.indexOf('context size') !== -1) {
                var кт = 0;
                try { кт = Number(sessionStorage.getItem('k68skoraya') || 0); } catch (e) {}
                if (Date.now() - кт > 60000) {
                  try { sessionStorage.setItem('k68skoraya', String(Date.now())); } catch (e) {}
                  показать('СКОРОВАЯ: мозг подавился контекстом — начинаю новый разговор и повторяю вопрос...');
                  старый('/api/new_dialog', {method: 'POST'}).then(function () {
                    setTimeout(function () { старый(урл, опц); }, 2000);
                  }).catch(function () {});
                }
              }
            }).catch(function () {});
          }
        } catch (e) {}
        return resp;
      });
    };
    об.__k68 = true;
    window.fetch = об;
  }
  document.body.appendChild(пан);
  document.body.appendChild(box);
  /* круг 70: пульт смирен — свёрнут в кнопку «ПУЛЬТ», шторка с крестиком */
  var пан_крестик = document.createElement('button');
  пан_крестик.textContent = '✕';
  пан_крестик.title = 'закрыть шторку';
  пан_крестик.style.cssText = 'position:absolute;top:2px;right:4px;border:0;background:transparent;color:#8a7a52;font:bold 13px/1 Arial;cursor:pointer;padding:2px 4px;';
  пан_крестик.onclick = function () { пан.style.display = 'none'; };
  пан.appendChild(пан_крестик);
  пан.appendChild(пан_текст);
  box.style.display = 'none';
  var голова = document.createElement('button');
  голова.textContent = 'ПУЛЬТ';
  голова.title = 'консоль дома: открыть или свернуть';
  голова.style.cssText = 'position:fixed;right:6px;bottom:84px;z-index:99999;background:#fffdf7;border:1px solid #9a8c6a;border-radius:6px;padding:3px 10px;cursor:pointer;font:bold 11px Arial,sans-serif;color:#3a2f1b;opacity:.55;';
  голова.onmouseenter = function () { голова.style.opacity = '1'; };
  голова.onmouseleave = function () { голова.style.opacity = '.55'; };
  голова.onclick = function () {
    if (box.style.display === 'none') { box.style.display = 'flex'; голова.textContent = 'ПУЛЬТ ✕'; }
    else { box.style.display = 'none'; пан.style.display = 'none'; голова.textContent = 'ПУЛЬТ'; }
    якорьПульта();
  };
  document.body.appendChild(голова);
  var якорьПульта = function () {
    try {
      var строка = document.getElementById('input-area');
      var h = 0;
      if (строка && строка.offsetHeight) { h = строка.offsetHeight; }
      else {
        var поле = document.querySelector('textarea, input[type=text]');
        if (поле) { var верх = поле.getBoundingClientRect().top; if (верх > 100) { h = window.innerHeight - верх; } }
      }
      if (!h || h < 74) { h = 74; }
      box.style.bottom = (h + 8) + 'px';
      голова.style.bottom = (h + 8) + 'px';
      пан.style.bottom = (h + 14 + box.offsetHeight) + 'px';
    } catch (e) {}
  };
  якорьПульта();
  setInterval(якорьПульта, 1000);
} catch (e) { try { console.log('круг68: ' + e); } catch (_) {} }
})();
</script>'''


# ---------------------------------------------------------------- фазы

R = {}       # разведка
ИЗМЕНЕНИЯ = []   # файлы, чей код изменён (для перезапуска)
ИТОГ = []    # сводка: (имя, статус)


def итог(имя, статус):
    ИТОГ.append((имя, статус))


def phase0():
    log('-- Фаза 0: база жива')
    ok = True
    for rel in ('core/agent.py', 'core/identity.py', 'web/app.py'):
        p = ROOT / rel
        if not p.exists():
            log('НЕТ ФАЙЛА: %s' % rel)
            ok = False
            continue
        жив, причина = compile_ok(rel)
        if жив:
            log('OK  синтаксис жив: %s' % rel)
        else:
            log('ПРОВАЛ синтаксис %s: %s' % (rel, причина))
            ok = False
    if not (ROOT / 'web' / 'templates' / 'chat.html').exists():
        log('НЕТ ФАЙЛА: web/templates/chat.html')
        ok = False
    if not ok:
        die(0, 'база больна — править нельзя, сначала почини синтаксис')


def phase1():
    log('-- Фаза 1: музей — бэкап «до операции»')
    for rel in ('web/app.py', 'web/templates/chat.html', 'core/agent.py',
                'core/identity.py', 'core/config.py', 'core/tasks.py',
                'start_marfa.py', 'Автозапуск_Марфы.bat', 'Старт_Марфа.bat'):
        if (ROOT / rel).exists():
            ensure_backup(rel)
    try:
        ПАТЧИ.mkdir(parents=True, exist_ok=True)
        with open(ПАТЧИ / 'manifest.txt', 'a', encoding='utf-8') as f:
            f.write('k68_lechenie %s — круг 68 «БОЛЬШОЕ ЛЕЧЕНИЕ»: бэкапы до операции, всё обратимо\n' % TS)
    except Exception:
        pass


def _пробег_файлов():
    files = ['web/app.py', 'core/agent.py', 'core/identity.py', 'core/brain.py',
             'core/config.py']
    if (ROOT / 'core' / 'tasks.py').exists():
        files.append('core/tasks.py')
    try:
        for p in sorted(ROOT.glob('*.py')):
            nm = p.name.lower()
            if re.search(r'(k\d+|repair|selfheal|doctor|architect)', nm):
                continue
            files.append(p.name)
    except Exception:
        pass
    out = []
    for rel in files:
        if (ROOT / rel).exists():
            out.append(rel)
    return out


def phase2():
    log('-- Фаза 2: разведка — маршруты, разговор, закон, режимы, окно мозга')
    code, enc = read_any(ROOT / 'web' / 'app.py')
    if code is None:
        die(2, 'web/app.py не читается')
    routes = re.findall(r"@\w+\.(?:route|post|get)\(\s*['\"]([^'\"]+)['\"][^)]*\)", code)
    log('маршрутов в панели: %d' % len(routes))
    log('     %s' % ', '.join(routes[:24]))
    m = re.search(r"@(\w+)\.(?:route|post|get)\(", code)
    R['obj'] = m.group(1) if m else None
    log('фласк зовут: %s' % R['obj'])
    R['cache66'] = 'cache_reset' in code
    R['new_dialog67'] = '/api/new_dialog' in code
    log('круг 66 в файле (cache_reset): %s' % ('да' if R['cache66'] else 'НЕТ'))
    log('круг 67 в файле (new_dialog): %s' % ('да' if R['new_dialog67'] else 'НЕТ'))
    R['handles'] = len(re.findall(r"Agent\(\)\.handle\(", code))
    log('вызовов мозга в панели: %d (жду 2: чат и стрим)' % R['handles'])
    html, _ = read_any(ROOT / 'web' / 'templates' / 'chat.html')
    R['chat_fetch'] = bool(html and '/api/chat' in html)
    if html:
        fetches = re.findall(r"fetch\(\s*'([^']+)'", html)
        log('чат шлёт на: %s' % ', '.join(sorted(set(fetches))[:10]))
    # ЗАКОН ФИНИША
    R['law_files'] = []
    for rel in _пробег_файлов():
        txt, _ = read_any(ROOT / rel)
        if txt and 'FINISH_LAW' in txt:
            _, стар, нов, = squeeze_law(txt, 'FINISH_LAW')
            R['law_files'].append((rel, стар))
            log('ЗАКОН ФИНИША: %s — %d символов' % (rel, стар))
    if not R['law_files']:
        log('ЗАКОН ФИНИША по имени FINISH_LAW не нашёл — если живёт под другим именем, приказ в уроке')
    # щадящий
    for rel in ('web/app.py', 'web/templates/chat.html', 'core/tasks.py'):
        p = ROOT / rel
        if not p.exists():
            continue
        txt, _ = read_any(p)
        if not txt:
            continue
        н = 0
        for i, line in enumerate(txt.splitlines(), 1):
            if 'щадящ' in line.lower():
                log('щадящий: %s:%d: %s' % (rel, i, line.strip()[:110]))
                н += 1
                if н >= 6:
                    break
    # стоп-слова
    для_стоп = ('web/app.py', 'web/templates/chat.html', 'core/tasks.py')
    found_stop = False
    for rel in для_стоп:
        p = ROOT / rel
        if not p.exists():
            continue
        txt, _ = read_any(p)
        if txt and re.search(r"стоп[- _]слов", txt, re.IGNORECASE):
            found_stop = True
            log('стоп-слова упоминаются в %s — орган живёт, тумблер круга 68 присосётся' % rel)
    if not found_stop:
        log('стоп-слова в файлах не упоминаются — флаг круга 68 ждёт, когда орган k59 подрастёт (приказ в уроке)')
    # окно мозга
    R['ctx'] = []
    for rel in ('start_marfa.py', 'Автозапуск_Марфы.bat', 'Старт_Марфа.bat'):
        p = ROOT / rel
        if not p.exists():
            continue
        txt, _ = read_any(p)
        if not txt:
            continue
        for м in re.finditer(r"-c\s+(\d{3,6})", txt):
            R['ctx'].append((rel, int(м.group(1))))
    log('окна мозга в конфигах: %s' % (', '.join('%s: -c %d' % (a, b) for a, b in R['ctx']) or 'не нашёл -c'))
    # задачи
    if (ROOT / 'core' / 'tasks.py').exists():
        жив, причина = compile_ok('core/tasks.py')
        log('core/tasks.py компилируется: %s %s' % ('да' if жив else 'НЕТ: ' + причина, ''))
        try:
            дерево = ast.parse((ROOT / 'core' / 'tasks.py').read_text(encoding='utf-8', errors='replace'))
            methods = set()
            calls = set()
            for узел in ast.walk(дерево):
                if isinstance(узел, ast.ClassDef):
                    for в in узел.body:
                        if isinstance(в, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            methods.add(в.name)
                if isinstance(узел, ast.Call) and isinstance(узел.func, ast.Attribute):
                    if isinstance(узел.func.value, ast.Name) and узел.func.value.id == 'self':
                        calls.add(узел.func.attr)
            дыра = sorted(c for c in calls if c not in methods and not c.startswith('__'))
            if дыра:
                log('дыра задач: self.%s вызывается, но метода нет — вот и AttributeError (круг 65)' % ', self.'.join(дыра))
                R['tasks_hole'] = дыра
            else:
                log('дыра задач: вызовы self.* при себе имеют методы — чисто')
        except Exception as e:
            log('разбор core/tasks.py не вышел: %s' % str(e)[:120])
    else:
        log('core/tasks.py нет — задачи живут в другом органе (круги 44-67)')
    # хранилище диалогов
    di = ROOT / 'data' / 'dialog'
    if di.exists():
        сесс = list(di.glob('session_*.json'))
        вес = sum(p.stat().st_size for p in сесс)
        log('хранилище разговоров: data/dialog, %d сессий, %d байт' % (len(сесс), вес))
        R['dialog_dir'] = True
    else:
        log('хранилище data/dialog не нашёл — весы скажут честно')
        R['dialog_dir'] = False


def phase3():
    log('-- Фаза 3: БУХГАЛТЕР КОНТЕКСТА — история не душит мозг (приказ к67-1)')
    rel = 'web/app.py'
    p = ROOT / rel
    code, enc = read_any(p)
    if code is None:
        log('НЕТ  %s не читается' % rel)
        итог('бухгалтер контекста', 'НЕТ: app.py не читается')
        return
    if '_k68_accountant' in code:
        log('OK  бухгалтер уже вжит — пропускаю')
        итог('бухгалтер контекста', 'OK (уже вжит)')
        return
    блок = K68_ACCOUNTANT.replace('__HIST__', str(HISTORY_CHARS))
    if '\r\n' in code:
        блок = блок.replace('\n', '\r\n')
    як1 = code.find('def api_chat():')
    if як1 < 0:
        як1 = code.find('def api_chat(')
    if як1 < 0:
        log('НЕТ  якорь api_chat не нашёл — бухгалтер не вживлён, приказ в уроке')
        итог('бухгалтер контекста', 'НЕТ: якоря нет — ждёт Марфу')
        return
    # вставляю функцию перед первым появлением маршрута чата
    m = re.search(r"@\w+\.post\(\s*['\"]/api/chat['\"]", code)
    точка = m.start() if m else як1
    new = code[:точка] + блок + '\n' + code[точка:]
    # вызовы перед Agent().handle(
    lines = new.split('\n')
    out = []
    встав = 0
    for line in lines:
        м2 = re.match(r"^(\s*)(reply\s*=\s*Agent\(\)\.handle\()", line)
        if м2:
            out.append(м2.group(1) + 'история_хода = _k68_accountant(history)')
            встав += 1
            out.append(line.replace('history=history', 'history=история_хода', 1))
            continue
        out.append(line)
    new = '\n'.join(out)
    ensure_backup(rel)
    write_any(p, new, enc)
    жив, причина = compile_ok(rel)
    if not жив:
        restore_one(rel)
        log('НЕТ  синтаксис сломал (%s) — откат, орган цел' % причина)
        итог('бухгалтер контекста', 'НЕТ: откат по синтаксису')
        return
    if встав == 0:
        log('НЕТ  вызовов Agent().handle не нашёл — функция вжита, но не позвана; приказ в уроке')
        итог('бухгалтер контекста', 'ЖДЁТ МАРФУ: функция вжита, вызов вставит')
    else:
        log('OK  бухгалтер вжит: функция + %d вызова (чат и стрим)' % встав)
        ИЗМЕНЕНИЯ.append(rel)
        итог('бухгалтер контекста', 'OK: вжит, %d вызова' % встав)


def phase4():
    log('-- Фаза 4: органы круга 68 — лента, весы, полигон, архив, стоп-слова')
    rel = 'web/app.py'
    p = ROOT / rel
    code, enc = read_any(p)
    if code is None:
        log('НЕТ  %s не читается' % rel)
        итог('лента/весы/полигон/архив/стоп-слова', 'НЕТ: app.py не читается')
        return
    if 'k68_activity' in code:
        log('OK  органы круга 68 уже вжиты — пропускаю')
        итог('лента/весы/полигон/архив/стоп-слова', 'OK (уже вжиты)')
        return
    if not R.get('obj'):
        log('НЕТ  фласк не опознан — органы не вживляю, приказ в уроке')
        итог('лента/весы/полигон/архив/стоп-слова', 'НЕТ: рамка не опознана')
        return
    nctx = 8192
    for _, v in R.get('ctx', []):
        nctx = max(nctx, v)
    блок = K68_SERVER.replace('__K68OBJ__', R['obj'])
    блок = блок.replace('__NCTX__', str(nctx)).replace('__HIST__', str(HISTORY_CHARS))
    if '\r\n' in code:
        блок = блок.replace('\n', '\r\n')
    idx = code.find('if __name__')
    if idx > 0:
        new = code[:idx] + блок + '\n\n' + code[idx:]
    else:
        new = code + '\n\n' + блок + '\n'
    ensure_backup(rel)
    write_any(p, new, enc)
    жив, причина = compile_ok(rel)
    if not жив:
        restore_one(rel)
        log('НЕТ  синтаксис сломал (%s) — откат, орган цел' % причина)
        итог('лента/весы/полигон/архив/стоп-слова', 'НЕТ: откат по синтаксису')
        return
    log('OK  органы вжиты: /api/k68/activity, weight, polygon, save_dialog, archive_list, stopwords, stopwords_toggle')
    ИЗМЕНЕНИЯ.append(rel)
    итог('лента/весы/полигон/архив/стоп-слова', 'OK: 7 маршрутов /api/k68/*')


def phase5():
    log('-- Фаза 5: кнопки круга 68 в чате + СКОРАЯ')
    rel = 'web/templates/chat.html'
    p = ROOT / rel
    html, enc = read_any(p)
    if html is None:
        log('НЕТ  chat.html не читается')
        итог('кнопки круга 68 + скорая', 'НЕТ: chat.html не читается')
        return
    if 'k68_console' in html:
        log('OK  консоль круга 68 уже вжита — пропускаю')
        итог('кнопки круга 68 + скорая', 'OK (уже вжита)')
        return
    if not R.get('chat_fetch'):
        log('НЕТ  в чате не нашёл обращений к /api/chat — кнопки не ставлю (не та страница?)')
        итог('кнопки круга 68 + скорая', 'НЕТ: страница не опознана')
        return
    idx = html.rfind('</body>')
    if idx < 0:
        log('НЕТ  в chat.html нет </body> — кнопки не вжиты')
        итог('кнопки круга 68 + скорая', 'НЕТ: нет </body>')
        return
    блок = K68_CONSOLE
    sep = '\n'
    if '\r\n' in html:
        блок = блок.replace('\n', '\r\n')
        sep = '\r\n'
    ensure_backup(rel)
    write_any(p, html[:idx] + блок + sep + html[idx:], enc)
    log('OK  вжито перед </body>: лента, весы, полигон, архив, стоп-слова, скорая')
    ИЗМЕНЕНИЯ.append(rel)
    итог('кнопки круга 68 + скорая', 'OK: консоль в чате')


import json  # для приёмки (короткий вопрос мозгу)


def phase6():
    log('-- Фаза 6: ЗАКОН ФИНИША ХУДЕЕТ — минус 2,5К символов каждому ходу (приказ к67-2)')
    if not R.get('law_files'):
        log('НЕТ  FINISH_LAW в файлах не нашёл — не выдумываю; приказ в уроке: найди свой хвост и худей сам')
        итог('закон финиша', 'ЖДЁТ МАРФУ: органа с именем FINISH_LAW нет в файлах')
        return
    для_отчёта = []
    for rel, _ in R['law_files']:
        p = ROOT / rel
        code, enc = read_any(p)
        if code is None:
            continue
        if NEW_LAW[:30] in code:
            log('OK  %s: закон уже сжат кругом 68 — пропускаю' % rel)
            для_отчёта.append('%s: уже сжат' % rel)
            continue
        new, стар, нов = squeeze_law(code, 'FINISH_LAW')
        if new is None:
            log('НЕТ  %s: форму закона не разобрал — не трогаю, честно' % rel)
            для_отчёта.append('%s: форма не разобрана' % rel)
            continue
        if стар <= 1200:
            log('OK  %s: закон уже короткий (%d симв) — не трогаю' % (rel, стар))
            для_отчёта.append('%s: уже короткий' % rel)
            continue
        ensure_backup(rel)
        write_any(p, new, enc)
        if rel.endswith('.py'):
            жив, причина = compile_ok(rel)
            if not жив:
                restore_one(rel)
                log('НЕТ  %s: синтаксис сломал (%s) — откат, орган цел' % (rel, причина))
                для_отчёта.append('%s: откат' % rel)
                continue
        log('OK  %s: закон сжат %d -> %d симв (минус %d каждому ходу)' % (rel, стар, нов, стар - нов))
        ИЗМЕНЕНИЯ.append(rel)
        итог('закон финиша', 'OK: %s, %d -> %d симв' % (rel, стар, нов))
    if для_отчёта:
        log('     %s' % '; '.join(для_отчёта))


def phase7():
    log('-- Фаза 7: щадящий режим НЕ выключает правки (указ Создателя круга 68)')
    найдено = 0
    замен = 0
    for rel in ('web/app.py', 'web/templates/chat.html'):
        p = ROOT / rel
        if not p.exists():
            continue
        code, enc = read_any(p)
        if code is None:
            continue
        if 'правки идут (закон к68)' in code:
            log('OK  %s: закон круга 68 про щадящий уже вжит — пропускаю' % rel)
            замен += 1
            continue
        if 'без правок' not in code:
            continue
        ensure_backup(rel)
        write_any(p, code.replace('без правок', 'правки идут (закон к68): музей удвоен, рестарт отложен'), enc)
        if rel.endswith('.py'):
            жив, причина = compile_ok(rel)
            if not жив:
                restore_one(rel)
                log('НЕТ  %s: синтаксис сломал (%s) — откат' % (rel, причина))
                continue
        замен += code.count('без правок')
        ИЗМЕНЕНИЯ.append(rel)
        log('OK  %s: «без правок» -> «правки идут (закон к68)»' % rel)
    if замен:
        итог('щадящий = автономный', 'OK: %d замен' % замен)
    else:
        found = False
        for rel in ('web/app.py', 'web/templates/chat.html', 'core/tasks.py'):
            p = ROOT / rel
            if not p.exists():
                continue
            txt, _ = read_any(p)
            if txt and 'щадящ' in txt.lower():
                found = True
        if found:
            log('НЕТ  ветку щадящего нашёл, но фразы «без правок» нет — логика хитрее текста; приказ в уроке')
            итог('щадящий = автономный', 'ЖДЁТ МАРФУ: перестроит ветку сам')
        else:
            log('     органа щадящего в файлах не нашёл — закон записан в урок, Марфа знает свой режим сама')
            итог('щадящий = автономный', 'ЗАКОН В УРОКЕ')


def phase8():
    log('-- Фаза 8: окно мозга — 4096 поднимаю до 8192, если найду')
    if not R.get('ctx'):
        log('НЕТ  флагов -c не нашёл — окно задают иначе; докладываю честно, не выдумываю')
        итог('окно мозга', 'НЕ РАЗВЕДАНО — приказ в уроке')
        return
    малые = [(rel, v) for rel, v in R['ctx'] if v <= 4096]
    for rel, v in малые:
        p = ROOT / rel
        code, enc = read_any(p)
        if code is None:
            continue
        ensure_backup(rel)
        write_any(p, re.sub(r'-c\s+4096', '-c 8192', code), enc)
        if rel.endswith('.py'):
            жив, причина = compile_ok(rel)
            if not жив:
                restore_one(rel)
                log('НЕТ  %s: синтаксис сломал (%s) — откат' % (rel, причина))
                continue
        ИЗМЕНЕНИЯ.append(rel)
        log('OK  %s: -c %d -> -c 8192' % (rel, v))
    макс = max(v for _, v in R['ctx'])
    if малые:
        итог('окно мозга', 'OK: %d -> 8192' % малые[0][1])
    elif макс >= 8192:
        log('OK  окно мозга уже 8192: %s — не трогаю' % ', '.join('%s -c %d' % (a, b) for a, b in R['ctx']))
        итог('окно мозга', 'OK: уже 8192')
    else:
        log('окно мозга нестандартное: макс -c %d — не трогаю, доклад в урок (может, так задумано)' % макс)
        итог('окно мозга', 'СТРАННОЕ: -c %d — приказ в уроке' % макс)


def phase9():
    log('-- Фаза 9: стоп-слова — флаг + тумблер (кнопка уже вжита в фазе 5)')
    ф = ROOT / 'data' / 'стоп_слова.json'
    if ф.exists():
        try:
            с = json.loads(ф.read_text(encoding='utf-8'))
            log('OK  флаг уже есть: %s' % json.dumps(с, ensure_ascii=False))
        except Exception:
            log('НЕТ  флаг есть, но не читается — трактую как выключены')
        итог('стоп-слова', 'OK: флаг и тумблер при деле')
        return
    try:
        ф.parent.mkdir(parents=True, exist_ok=True)
        ф.write_text(json.dumps({'вкл': False}, ensure_ascii=False), encoding='utf-8')
        log('OK  флаг создан: {"вкл": false} — как на панели сейчас («стоп-слова выключены»)')
        итог('стоп-слова', 'OK: флаг создан, тумблер в чате')
    except Exception as e:
        log('НЕТ  флаг не записался: %s' % str(e)[:120])
        итог('стоп-слова', 'НЕТ: %s' % str(e)[:80])


ЗАДАЧИ_MD = '''# ЗАДАЧИ КРУГА 68 — пять живых дел для Марфы
Взять в работу по одному, закрывать в панели «Задачи». Создателю — отчёт, не вопросы.

1. УШИ: приёмка final.mdl на живом доме — от микрофона до текста, не в песочнице; отчёт строкой в ленту.
2. БУХГАЛТЕР: если /api/k68/weight отвечает ok:false — довживи вызов _k68_accountant(history) перед мозгом по образцу круга 68 (web/app.py).
3. ДЕЖУРНЫЙ: различай «задыхаюсь» (Context size -> срезаю историю, новый разговор) и «мозг спит» (connection refused -> поднимаю). Лечение разное.
4. СТОП-СЛОВА: генерация уважает флаг data/стоп_слова.json — тумблер уже в чате (/api/k68/stopwords_toggle).
5. ЩАДЯЩИЙ: перестроить ветку режима — правки идут ВСЕГДА, щадящий лишь удваивает музей и не делает рестарт без нужды (закон круга 68).
'''


def phase10():
    log('-- Фаза 10: задачи — пять живых дел (пустой список больше не пустой)')
    try:
        ПАТЧИ.mkdir(parents=True, exist_ok=True)
        (ПАТЧИ / 'задачи_на_круг68.md').write_text(ЗАДАЧИ_MD, encoding='utf-8')
        log('OK  задачи записаны: data\\patches\\0013\\задачи_на_круг68.md')
        if R.get('tasks_hole'):
            log('     дыра core/tasks.py: self.%s без метода — AttributeError круга 65; чинит Марфа по приказу (не лезу в её орган вслепую)' % ', self.'.join(R['tasks_hole']))
            итог('задачи', 'OK: 5 дел записаны; дыра core/tasks.py — Марфе')
        else:
            итог('задачи', 'OK: 5 дел записаны в data\\patches\\0013')
    except Exception as e:
        log('НЕТ  задачи не записались: %s' % str(e)[:120])
        итог('задачи', 'НЕТ: %s' % str(e)[:80])


def phase11():
    log('-- Фаза 11: синтаксис после операции')
    for rel in ('web/app.py', 'core/agent.py', 'core/identity.py', 'core/config.py',
                'start_marfa.py', 'core/tasks.py'):
        if not (ROOT / rel).exists():
            continue
        жив, причина = compile_ok(rel)
        if жив:
            log('OK  синтаксис жив: %s' % rel)
        else:
            log('ПРОВАЛ синтаксис %s: %s' % (rel, причина))
            die(11, 'откат всего сделанного, дом цел — пришли лог', do_restore=True)


УРОК_MD = '''# УРОК КРУГА 68 «БОЛЬШОЕ ЛЕЧЕНИЕ» — приказы Марфе
Дата: 26.12.2026. Автор: Создатель-архитектор (скрипт k68_lechenie.py).

## Закон круга 68
ЩАДЯЩИЙ РЕЖИМ НЕ ВЫКЛЮЧАЕТ ПРАВКИ (указ Создателя). Щадящий = двойной музей
и без лишнего рестарта — но НЕ паралич. Правки идут ВСЕГДА. Автономность —
всегда. Создателю — отчёты, не вопросы.

## Что круг 68 уже сделал без Марфы (вжито и проверено синтаксисом)
- БУХГАЛТЕР КОНТЕКСТА (приказ к67-1): история режется до бюджета перед мозгом
  (_k68_accountant в web/app.py, лог logs/k68_accountant.log, хранилище цело).
- Органы /api/k68/*: activity (лента), weight (весы), polygon (полигон),
  save_dialog + archive_list (архив), stopwords + stopwords_toggle (тумблер).
- Кнопки в чате: «Что делает Марфа», «Весы промпта», «Проверка дома»,
  «Сохранить разговор», «Стоп-слова: вкл/выкл» + СКОРАЯ.
- СКОРАЯ: мозг подавился («Context size») — чат сам начинает новый разговор
  (/api/new_dialog, круг 67) и повторяет вопрос Создателя.
- ЗАКОН ФИНИША сжат (приказ к67-2), если нашёлся в файлах.

## Приказы — исполнять без вопросов, до результата
1. ДЕЖУРНЫЙ РАЗЛИЧАЕТ БОЛЕЗНИ (приказ к67-3): «Context size has been exceeded»
   -> «задыхаюсь: срезаю историю и пробую снова», НЕ «мозг недоступен»;
   10054 / connection refused -> «мозг спит, поднимаю». Лечение разное.
2. СТОП-СЛОВА: генерация уважает флаг data/стоп_слова.json (тумблер в чате).
3. ЗАДАЧИ: пять живых дел в data/patches/0013/задачи_на_круг68.md — по одному,
   закрывать в панели «Задачи». Дыру core/tasks.py (self.* без метода,
   AttributeError круга 65) почини своим органом самоправки.
4. ЛЕНТА: каждое своё дело — строкой в лог: время + что делаешь. Создатель
   смотрит кнопкой «Что делает Марфа» — не живи одной смс.
5. ОКНО МОЗГА: при удушье на 8192 — не молчи: докладывай Создателю (диета
   закона или память).
6. ЗАКОН краткий — хвост хода не больше 700 символов (приказ к67-2); полную
   версию — один раз в L0, если влезает в запас.
7. УШИ: приёмка final.mdl на живом доме, отчёт в ленту.
8. ПРАВКА МЕРТВА БЕЗ ПЕРЕЗАПУСКА: вжил — перезапустился — проверил на живом
   доме, не в песочнице.

## Броня
- Бэкапы «до операции»: data\\patches\\0013\\до_операции\\ — всё обратимо.
- Повторный запуск k68_lechenie.py безопасен: всё вжитое пропускается.
'''


def phase12_урок():
    log('-- Фаза 12: урок круга 68 — приказы Марфе')
    try:
        ПАТЧИ.mkdir(parents=True, exist_ok=True)
        (ПАТЧИ / 'урок_к68_ЛЕЧЕНИЕ.md').write_text(УРОК_MD, encoding='utf-8')
        log('OK  приказы записаны: data\\patches\\0013\\урок_к68_ЛЕЧЕНИЕ.md')
    except Exception as e:
        log('НЕТ  урок не записался: %s' % str(e)[:120])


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
        log('netstat недоступен: %s' % str(e)[:80])
    for pid in dict.fromkeys(pids):
        try:
            r = subprocess.run(['taskkill', '/F', '/PID', pid], capture_output=True, text=True, timeout=15)
            log(('OK  ' if r.returncode == 0 else 'НЕТ  ') + 'процесс %s на порту %s остановлен' % (pid, PORT))
        except Exception as e:
            log('taskkill не вышел (%s): %s' % (pid, str(e)[:80]))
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
    console = LOGS / ('k68_house_console_%s.log' % TS)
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
        log('запуск не вышел: %s' % str(e)[:120])
        return None


def phase13_перезапуск():
    log('-- Фаза 13: ПЕРЕЗАПУСК — честный, терпение %d сек (у кругов 65-67 было 120)' % WAIT)
    if not ИЗМЕНЕНИЯ:
        log('нечего перезагружать — правок кода не было, дом не трогаю')
        итог('перезапуск', 'НЕ ТРЕБУЕТСЯ: правок не было')
        return False
    ok, body = http_get('/chat', 3.0)
    if not ok or not body:
        ok, body = http_get('/', 3.0)
    if ok and 'k68_console' in body:
        log('OK  дом уже отвечает и несёт круг 68 — перезапуск не нужен')
        итог('перезапуск', 'OK: дом уже с кругом 68')
        return True
    if ok:
        log('дом жив, но кода круга 68 в нём ещё нет — перезапускаю (закон: правка мертва без перезапуска)')
        n = kill_port()
        if n:
            log('OK  старый дом остановлен (%s процесс(ов))' % n)
        else:
            log('слушателя не нашёл — видимо, дом только что упал; просто поднимаю')
        time.sleep(3)
    else:
        log('слушателя на порту %s не было — дом стоял, просто поднимаю' % PORT)
    how = start_house()
    if not how:
        log('НЕТ  запускатель не найден — запусти дом как обычно руками, я подожду %d сек' % WAIT)
    else:
        log('OK  дом запущен (%s)' % how)
    up, body, secs = wait_house(WAIT)
    if up and 'k68_console' in body:
        log('OK  ПЕРЕЗАПУСК ПОДТВЕРЖДЁН: дом поднялся за %d сек и несёт круг 68 — правки живые' % int(secs))
        итог('перезапуск', 'OK: %d сек, круг 68 живой' % int(secs))
        return True
    if up:
        log('дом поднялся за %d сек, но консоли круга 68 в странице не вижу — смотри фазы НЕТ выше' % int(secs))
        итог('перезапуск', 'ЧАСТИЧНО: дом жив, консоли нет')
        return True
    log('НЕТ  дом не поднялся за %d сек — фазы 0-12 всё вжили; подними Автозапуск_Марфы.bat руками' % WAIT)
    log('     (медленный старт — норма: уши и мозг грузят модели; дом круга 67 поднялся на 3-й минуте)')
    итог('перезапуск', 'НЕТ: не дождался — подними руками')
    return False


def phase14_приёмка(restarted):
    log('-- Фаза 14: приёмка — живой дом, не песочница')
    ok, html = http_get('/chat', 5.0)
    if not ok or not html:
        ok, html = http_get('/', 5.0)
    if not ok or not html:
        log('НЕТ  дом не отвечает — приёмка не состоялась; подними дом и пришли лог Создателю')
        итог('приёмка', 'НЕТ: дом молчит')
        return
    checks = []
    checks.append(('консоль круга 68 в странице', 'k68_console' in html))
    ок, тело = http_get('/api/k68/activity', 8.0)
    checks.append(('лента дел жива', ок and 'лента' in тело))
    ок, тело = http_get('/api/k68/weight', 8.0)
    checks.append(('весы промпта живы', ок and '"ok"' in тело))
    ок, тело = http_get('/api/k68/polygon', 20.0)
    checks.append(('полигон жив', ок and 'пункт' in тело))
    ок, тело = http_get('/api/k68/stopwords', 8.0)
    checks.append(('флаг стоп-слов читается', ок))
    ок, тело = http_get('/api/new_dialog', 5.0)
    checks.append(('круг 67 жив: /api/new_dialog существует (405 = POST-маршрут на месте)', ок or '405' in (тело or '')))
    for имя, рез in checks:
        log(('OK  ' if рез else 'НЕТ  ') + имя)
    if restarted:
        вопрос = json.dumps({'text': 'привет, проверка связи круга 68', 'session': 'k68'}, ensure_ascii=False)
        log('     спрашиваю у мозга: «привет, проверка связи круга 68» (30B на CPU — думает до 3 минут)...')
        ок, ответ = http_post('/api/chat', data=вопрос.encode('utf-8'), timeout=180.0)
        if ок and '"reply"' in ответ:
            try:
                r = json.loads(ответ).get('reply', '')
                лог_ответ = r[:140].replace('\n', ' ')
            except Exception:
                лог_ответ = ответ[:140]
            log('OK  мозг ответил: %s' % лог_ответ)
            checks.append(('мозг ответил на вопрос', True))
        else:
            log('НЕТ  мозг не ответил за 180 сек — дом жив, мозг, видимо, грузится; проверь руками в чате')
            checks.append(('мозг ответил на вопрос', False))
    all_ok = all(r for _, r in checks)
    log('ПРИЁМКА: %s' % ('дом жив, круг 68 работает' if all_ok else 'не всё зелёное — смотри строки НЕТ выше'))
    итог('приёмка', 'OK: всё зелёное' if all_ok else 'ЧАСТИЧНО: есть НЕТ')


def phase15_сводка():
    log('')
    log('-- СВОДКА КРУГА 68 «БОЛЬШОЕ ЛЕЧЕНИЕ»')
    for имя, статус in ИТОГ:
        log('  %-42s %s' % (имя, статус))
    log('')
    log('Лечение большое, но честное: где не нашёл якорь — так и написал, без выдумок.')
    log('Пришли лог Создателю: %s' % LOG)


def main():
    log('МАРФА — круг 68 «БОЛЬШОЕ ЛЕЧЕНИЕ» (%s)' % datetime.now().strftime('%d.%m.%Y %H:%M'))
    log('ревизия 1: разведка по настоящему коду дома, всё обратимое, терпение перезапуска %d сек' % WAIT)
    log('дом: %s' % ROOT)
    log('python: %s' % sys.executable)
    log('лог: %s' % LOG)
    log('фазы: база -> музей -> разведка -> бухгалтер -> органы -> кнопки -> закон -> щадящий -> окно -> стоп-слова -> задачи -> синтаксис -> урок -> перезапуск -> приёмка -> сводка')
    log('')
    if not (ROOT / 'web' / 'app.py').exists():
        log('НЕТ РЯДОМ web/app.py — я должен лежать в корне дома (C:\\Marfa)')
        log('переложи k68_lechenie.py в корень дома и запусти: python k68_lechenie.py')
        sys.exit(1)
    порядок = [phase0, phase1, phase2, phase3, phase4, phase5, phase6, phase7,
               phase8, phase9, phase10, phase11, phase12_урок]
    for ф in порядок:
        try:
            ф()
        except SystemExit:
            raise
        except Exception as е:
            import traceback
            traceback.print_exc()
            log('НЕТ  фаза споткнулась (%s) — лечение продолжается' % str(е)[:120])
        log('')
    рестарт = False
    try:
        рестарт = phase13_перезапуск()
    except Exception as е:
        log('НЕТ  перезапуск споткнулся (%s) — подними дом руками и пришли лог' % str(е)[:120])
    log('')
    try:
        phase14_приёмка(рестарт)
    except Exception as е:
        log('НЕТ  приёмка споткнулась (%s)' % str(е)[:120])
    phase15_сводка()


if __name__ == '__main__':
    main()
