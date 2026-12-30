# -*- coding: utf-8 -*-
# marfa_repair7.py — «протезы и прививки»: хозяйственный круг после пересадки.
#
# Почему этот скрипт: после repair6 мозг жив (порт 8082, движок b13368,
# модель Qwen4-35B-A3B-Uncensored-AD-Q5_K_M, загрузка 21 с), но панель сама
# призналась в двух хромотах:
#   уши   — {"state":"no_sounddevice","error":"pip install sounddevice"}:
#           в питоне дома нет пакета sounddevice. Та же болезнь, что была
#           с flask: обновление системы пересобрало venv и вынесло пакеты.
#   страж — guard_audit_verdict: "TAMPERED": он следит за целостностью
#           файлов, а мы честно меняли движок (52 файла) и конфиги, плюс
#           само обновление системы до нас. Отключать стража не будем:
#           сегодня — только осмотр, где он живёт и где его отпечатки;
#           переснимем отпечатки в следующем круге, когда все ремонты
#           закончатся.
# Плюс прививка на будущее: вписать все пакеты в requirements.txt, чтобы
# следующее обновление системы не уносило аптечку дома.
#
# Что делает скрипт:
#   1) Разговорный тест мозга: просит ответить одним словом — окончательное
#      доказательство, что дом не просто «открывает порт», а думает.
#   2) Находит питон, которым дом запускает панель, и ревизует аптечку:
#      flask, requests, numpy, sounddevice, openai, vosk, torch, chromadb, pytest.
#   3) Ставит ТОЛЬКО отсутствующие лёгкие пакеты (тяжёлые torch/chromadb —
#      только с флагом --heavy; torch качается CPU-сборкой, не CUDA-слон).
#   4) Дописывает недостающее в requirements.txt (старый — в backup).
#   5) Проверяет микрофоны через sounddevice и смотрит, что панель думает
#      про уши. Если уши спят лишь потому, что панель стартовала до
#      установки пакета — по флагу --restart-panel аккуратно перезапускает
#      панель: снимает только её PID с порта 5001, стартует её же командой
#      из start_marfa.json, ждёт /api/health до MARFA_PANEL_WAIT секунд.
#   6) Осматривает стража: где в доме живёт guard_audit и где лежат его
#      отпечатки (baseline/хэши). НИЧЕГО у стража не меняет.
#
# Ручки (переменные окружения):
#   MARFA_ROOT=C:\Marfa        — корень дома (умолчание: папка самого скрипта)
#   MARFA_DRY_RUN=1            — только осмотр: не ставить пакеты, не трогать
#                                requirements.txt, не перезапускать панель
#   MARFA_RESTART_PANEL=1      — то же, что флаг --restart-panel
#   MARFA_HEAVY=1              — то же, что флаг --heavy (torch, chromadb)
#   MARFA_TALK_WAIT=600        — сколько секунд ждать первый ответ мозга
#   MARFA_PANEL_WAIT=180       — сколько секунд ждать подъём панели
#   MARFA_PIP_TIMEOUT=2400     — сколько секунд ждать pip на один пакет
#   MARFA_PANEL_URL=http://127.0.0.1:5001
#   MARFA_BRAIN_URL=http://127.0.0.1:8082   (обычно берётся из панели точнее)
#
# Запуск:  cd /d C:\Marfa && python marfa_repair7.py
#          (то же с --restart-panel | --heavy | --dry-run)
# Ничего не удаляет; правки с backup; мозг и глаза не трогает; админ не нужен.

import os
import re
import sys
import json
import time
import shutil
import subprocess
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime

IS_WIN = (os.name == "nt")
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

_root_env = os.environ.get("MARFA_ROOT", "")
ROOT = Path(_root_env).resolve() if _root_env else Path(__file__).resolve().parent

DRY_RUN = os.environ.get("MARFA_DRY_RUN", "0") == "1"
RESTART_PANEL = os.environ.get("MARFA_RESTART_PANEL", "0") == "1"
HEAVY_MODE = os.environ.get("MARFA_HEAVY", "0") == "1"
TALK_WAIT = int(os.environ.get("MARFA_TALK_WAIT", "600"))
PANEL_WAIT = int(os.environ.get("MARFA_PANEL_WAIT", "180"))
PIP_TIMEOUT = int(os.environ.get("MARFA_PIP_TIMEOUT", "2400"))
PANEL_URL = os.environ.get("MARFA_PANEL_URL", "http://127.0.0.1:5001").rstrip("/")
BRAIN_URL = os.environ.get("MARFA_BRAIN_URL", "http://127.0.0.1:8082").rstrip("/")

for _a in sys.argv[1:]:
    _l = _a.lower()
    if _l in ("--restart-panel", "--restart_panel"):
        RESTART_PANEL = True
    elif _l == "--heavy":
        HEAVY_MODE = True
    elif _l in ("--dry-run", "--dry_run", "--dryrun"):
        DRY_RUN = True

LIGHT_PKGS = ["flask", "requests", "numpy", "sounddevice", "openai", "vosk"]
HEAVY_PKGS = {"torch": ["--index-url", "https://download.pytorch.org/whl/cpu"],
              "chromadb": []}
CANON_REQ = ["flask", "requests", "numpy", "sounddevice",
             "openai", "vosk", "torch", "chromadb", "pytest"]
AUDIT_PKGS = CANON_REQ[:]
REQ_COMMENTS = {
    "torch": "   # CPU-сборка: pip install torch --index-url https://download.pytorch.org/whl/cpu",
    "pytest": "   # только для тестов",
}

AUDIT_SNIPPET = (
    "import importlib.util as u\n"
    "for m in %r:\n"
    "    st = '?'\n"
    "    try:\n"
    "        st = 'OK' if u.find_spec(m) else 'MISSING'\n"
    "    except Exception as e:\n"
    "        st = 'ERR:' + str(e)[:60]\n"
    "    print(m + ':' + st)\n"
) % (AUDIT_PKGS,)

EARS_SNIPPET = (
    "import sounddevice as sd\n"
    "ds = sd.query_devices()\n"
    "ins = [d['name'] for d in ds if d.get('max_input_channels', 0) > 0]\n"
    "print('УСТРОЙСТВ: ' + str(len(ds)) + ' | ВХОДОВ (микрофонов): ' + str(len(ins)))\n"
    "for n in ins[:5]:\n"
    "    print('  вход: ' + str(n))\n"
)

# --- защита от юникод-падения при редиректе вывода в файл (баг repair4) ---
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass

LOGDIR = ROOT / "logs"
try:
    LOGDIR.mkdir(parents=True, exist_ok=True)
except Exception:
    LOGDIR = None
LOGPATH = (LOGDIR / ("repair7_%s.log" % TS)) if LOGDIR else None
_fh = None
if LOGPATH:
    try:
        _fh = open(LOGPATH, "a", encoding="utf-8", buffering=1)
    except Exception:
        _fh = None


class _Tee(object):
    def __init__(self, base, fh):
        self.base = base
        self.fh = fh

    def write(self, s):
        try:
            self.base.write(s)
        except Exception:
            pass
        if self.fh:
            try:
                self.fh.write(s)
            except Exception:
                pass
        return len(s)

    def flush(self):
        try:
            self.base.flush()
        except Exception:
            pass
        if self.fh:
            try:
                self.fh.flush()
            except Exception:
                pass

    def reconfigure(self, **kw):
        try:
            self.base.reconfigure(**kw)
        except Exception:
            pass


sys.stdout = _Tee(sys.stdout, _fh)
sys.stderr = _Tee(sys.stderr, _fh)


def out(msg=""):
    try:
        print(msg, flush=True)
    except Exception:
        pass


def hdr(t):
    out("")
    out("===== %s =====" % t)


def minor(t):
    out("")
    out("---- %s ----" % t)


def hsize(n):
    try:
        n = float(n)
    except Exception:
        return "?"
    if n < 0:
        return "?"
    for u in ("Б", "КБ", "МБ", "ГБ"):
        if n < 1024:
            if u == "Б":
                return "%d %s" % (int(n), u)
            return "%.1f %s" % (n, u)
        n /= 1024.0
    return "%.1f ТБ" % n


def probe(url, timeout=4):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            body = r.read(4000).decode("utf-8", "replace")
            return r.status, body
    except urllib.error.HTTPError as e:
        try:
            body = e.read(4000).decode("utf-8", "replace")
        except Exception:
            body = ""
        return e.code, body
    except Exception:
        return None, ""


def post_json(url, obj, timeout=60):
    data = json.dumps(obj).encode("utf-8")
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            body = e.read(4000).decode("utf-8", "replace")
        except Exception:
            body = ""
        return e.code, body
    except Exception as ex:
        return None, str(ex)


def read_smart(p):
    try:
        raw = Path(p).read_bytes()
    except Exception:
        return None, None
    cand = ["utf-8-sig", "utf-8", "cp1251"] if raw[:3] == b"\xef\xbb\xbf" \
        else ["utf-8", "utf-8-sig", "cp1251"]
    for enc in cand:
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return None, None


def write_smart(p, text, enc):
    with open(p, "w", encoding=enc, newline="") as f:
        f.write(text)


def split_cmd(s):
    try:
        import shlex
        parts = shlex.split(s, posix=False)
    except Exception:
        parts = s.split()
    return [x.strip('"').strip("'").strip('"') for x in parts
            if x.strip('"').strip("'").strip('"')]


def _collect_strings(node, acc):
    if isinstance(node, str):
        acc.append(node)
    elif isinstance(node, dict):
        for v in node.values():
            _collect_strings(v, acc)
    elif isinstance(node, (list, tuple)):
        for v in node:
            _collect_strings(v, acc)


def run_py(py, snippet, timeout=300):
    try:
        r = subprocess.run([str(py), "-c", snippet],
                            capture_output=True, timeout=timeout)
        txt = ((r.stdout or b"").decode("utf-8", "replace")
               + (r.stderr or b"").decode("utf-8", "replace"))
        return r.returncode, txt
    except Exception as ex:
        return None, str(ex)


def start_conf_path():
    jpath = ROOT / "start_marfa.json"
    if not jpath.exists():
        for p in sorted(ROOT.glob("*.json")):
            if "start" in p.name.lower():
                return p
    return jpath if jpath.exists() else None


def conf_strings():
    strs = []
    jpath = start_conf_path()
    if jpath is not None:
        text, _ = read_smart(jpath)
        if text:
            try:
                _collect_strings(json.loads(text), strs)
            except Exception:
                pass
    for pat in ("*.bat", "*.cmd", "*.ps1"):
        for p in sorted(ROOT.glob(pat)):
            text, _ = read_smart(p)
            if text:
                strs.extend(text.splitlines())
    return strs, jpath


def find_house_python():
    """Питон, которым дом запускает панель: ищем в start-конфигах и скриптах."""
    strs, jpath = conf_strings()
    cands = []
    for s in strs:
        for m in re.findall(r"[A-Za-z]:\\[^\s\"']*?pythonw?\.exe", s):
            cands.append(Path(m))
        for m in re.findall(r"(?:[\w.\-]+[\\/])+pythonw?\.exe", s):
            pp = Path(m)
            if not pp.is_absolute():
                pp = ROOT / m
            cands.append(pp)
    for p in cands:
        try:
            if p.exists():
                return p, "указан в start-конфигах дома"
        except Exception:
            pass
    for d in ("venv", ".venv", "env"):
        p = ROOT / d / "Scripts" / "python.exe"
        if p.exists():
            return p, "стандартное место (%s\\Scripts)" % d
    return Path(sys.executable), \
        "НЕ НАШЁЛ питон дома — взял тот, что запустил скрипт (осторожно!)"


def find_panel_command():
    """Команда панели: строка с panel/5001/flask в start-конфигах."""
    strs, _ = conf_strings()

    def looks_cmd(s):
        lo = s.lower()
        return any(k in lo for k in ("python", "flask", ".py", ".exe"))

    cands = [s for s in strs
             if looks_cmd(s) and any(k in s.lower() for k in ("panel", "5001", "flask"))
             and "llama" not in s.lower()]
    cands.sort(key=lambda s: (0 if "panel" in s.lower() else 1, -len(s)))
    return cands[0].strip()[:400] if cands else None


def pid_on_port(port):
    if not IS_WIN:
        return None
    try:
        r = subprocess.run(["netstat", "-ano"], capture_output=True, timeout=60)
    except Exception:
        return None
    txt = (r.stdout or b"").decode("utf-8", "replace")
    for ln in txt.splitlines():
        if (":%d" % port) in ln and "LISTENING" in ln.upper():
            toks = ln.split()
            if toks:
                return toks[-1]
    return None


def start_panel(cmd, house_py):
    parts = split_cmd(cmd)
    if not parts:
        return None, "пустая команда"
    exe = parts[0]
    if exe.lower() in ("start", "cmd", "cmd.exe", "powershell", "powershell.exe",
                       "pwsh", "pwsh.exe"):
        return None, ("составная команда (%s ...): панель поднимай обычной "
                      "кнопкой/скриптом дома" % exe)
    p = Path(exe)
    if not p.is_absolute():
        p = None
        # «python app.py» без путей — надёжнее взять питон дома, найденный в Шаге 2
        if exe.lower() in ("python", "python.exe", "pythonw", "pythonw.exe",
                           "py", "py.exe") and house_py is not None:
            try:
                if Path(house_py).exists():
                    p = Path(house_py)
            except Exception:
                p = None
        if p is None:
            which = shutil.which(exe)
            cands = [Path(which) if which else None, ROOT / exe, Path(exe)]
            for c in cands:
                try:
                    if c and c.exists():
                        p = c
                        break
                except Exception:
                    pass
        if p is None:
            return None, "не нашёл исполнимый файл: %s" % exe
    if not p.exists():
        return None, "не нашёл исполнимый файл: %s" % exe
    logp = (LOGDIR / ("panel_restart_%s.log" % TS)) if LOGDIR else None
    fh = subprocess.DEVNULL
    if logp:
        try:
            fh = open(logp, "wb")
        except Exception:
            fh = subprocess.DEVNULL
    kwargs = {"cwd": str(ROOT), "stdout": fh, "stderr": subprocess.STDOUT}
    if IS_WIN:
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        proc = subprocess.Popen([str(p)] + parts[1:], **kwargs)
    except Exception as ex:
        return None, "не смог запустить: %s" % ex
    return proc, "панель запущена: %s (её лог: %s)" % (p, logp if logp else "-")


def pip_install(py, pkg, extra):
    out("  ставлю: %s%s ..." % (pkg, (" (%s)" % " ".join(extra)) if extra else ""))
    cmd = [str(py), "-m", "pip", "install", "--prefer-binary",
           "--disable-pip-version-check", "--no-input"] + extra + [pkg]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=PIP_TIMEOUT)
    except subprocess.TimeoutExpired:
        out("  [!!] %s: pip застрял (>%d с) — пропускаю" % (pkg, PIP_TIMEOUT))
        return False
    except Exception as ex:
        out("  [!!] %s: pip не запустился: %s" % (pkg, ex))
        return False
    txt = ((r.stdout or b"").decode("utf-8", "replace")
           + (r.stderr or b"").decode("utf-8", "replace")).strip()
    if r.returncode == 0:
        out("  [OK] поставлен: %s" % pkg)
        return True
    out("  [!!] НЕ поставился: %s (код %s)" % (pkg, r.returncode))
    for ln in txt.splitlines()[-10:]:
        out("      " + ln[:190])
    return False


def main():
    facts = []
    bdir = ROOT / "backup" / ("repair7_" + TS)
    out("marfa_repair7 — «протезы и прививки»: уши, прививка requirements.txt, осмотр стража")
    out("Время: %s | система: %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), sys.platform))
    out("Дом: %s" % ROOT)
    out("Ручки: DRY_RUN=%d | RESTART_PANEL=%d | HEAVY=%d | TALK_WAIT=%d | "
        "PANEL_WAIT=%d | PIP_TIMEOUT=%d | PANEL=%s"
        % (1 if DRY_RUN else 0, 1 if RESTART_PANEL else 0, 1 if HEAVY_MODE else 0,
           TALK_WAIT, PANEL_WAIT, PIP_TIMEOUT, PANEL_URL))
    out("Лог: %s" % (LOGPATH or "не создан (нет прав на logs)"))

    py = None
    missing = []
    installed = []

    # ---------- Шаг 1. Разговорный тест мозга ----------
    try:
        hdr("Шаг 1. Разговорный тест мозга (думает ли)")
        burl = BRAIN_URL
        st, body = probe(PANEL_URL + "/api/status", timeout=5)
        if st == 200:
            try:
                u = (json.loads(body).get("brain") or {}).get("url")
                if u:
                    burl = str(u).rstrip("/")
                    out("  панель подсказала адрес мозга: %s" % burl)
            except Exception:
                pass
        out("  Спрашиваю: «Ответь ровно одним словом: жив?»")
        out("  (первый раз мозг читает 40 ГБ с диска — жду до %d с, не мешай ему)" % TALK_WAIT)
        st, body = post_json(burl + "/v1/chat/completions",
                             {"messages": [{"role": "user",
                                            "content": "Ответь ровно одним словом: жив?"}],
                              "max_tokens": 48, "temperature": 0.1},
                             timeout=TALK_WAIT)
        reply = ""
        if st == 200:
            try:
                reply = json.loads(body)["choices"][0]["message"]["content"] or ""
            except Exception as ex:
                out("  [!!] ответ не разобрался: %r" % ex)
                out("      тело: %s" % body[:300])
        elif st in (404, 405):
            out("  /v1/chat/completions не отвечает — пробую старый /completion ...")
            st, body = post_json(burl + "/completion",
                                 {"prompt": "Ответь ровно одним словом: жив?",
                                  "n_predict": 48},
                                 timeout=TALK_WAIT)
            if st == 200:
                try:
                    reply = json.loads(body).get("content", "")
                except Exception:
                    reply = ""
        reply = re.sub(r"", "", reply or "",
                       flags=re.S | re.I).strip()
        if reply:
            shown = reply.replace("\n", " ")[:200]
            out("  [OK] МОЗГ ГОВОРИТ: «%s»" % shown)
            facts.append("Мозг не просто жив — отвечает: «%s»." % shown[:100])
        else:
            out("  [!!] Мозг не ответил (HTTP %s). %s"
                % (st, (body or "").strip().replace("\n", " ")[:200]))
            out("      Не паникуй: /health мог остаться живым. Пришли лог — посмотрим")
            out("      хвост logs\\llama_start_*.log от последнего запуска.")
            facts.append("Мозг жив по /health, но на вопрос не ответил (HTTP %s) — смотрим лог движка." % st)
    except Exception as ex:
        out("  [!!] шаг сорвался: %r — иду дальше" % ex)

    # ---------- Шаг 2. Ревизия аптечки ----------
    try:
        hdr("Шаг 2. Ревизия аптечки (питон дома)")
        py, py_src = find_house_python()
        out("  Питон дома: %s" % py)
        out("  Как нашёл: %s" % py_src)
        st, txt = run_py(py, AUDIT_SNIPPET, timeout=300)
        statuses = {}
        if st != 0:
            out("  [!!] аптечка не открылась: %s" % txt.strip()[:200])
        else:
            for ln in txt.strip().splitlines():
                ln = ln.strip()
                if ":" in ln:
                    k, _, v = ln.partition(":")
                    statuses[k.strip()] = v.strip()
                    mark = "[OK]" if v.strip() == "OK" else "[!!]"
                    out("  %s %-14s %s" % (mark, k.strip(), v.strip()))
        missing = [k for k, v in statuses.items() if v != "OK"]
        if missing:
            facts.append("Аптечка: не хватало %s." % ", ".join(missing))
        else:
            facts.append("Аптечка дома полная (все %d пакетов на месте)." % len(statuses))
    except Exception as ex:
        out("  [!!] шаг сорвался: %r — иду дальше" % ex)

    # ---------- Шаг 3. Уколы ----------
    try:
        hdr("Шаг 3. Уколы (ставим только отсутствующее)")
        if not missing:
            out("  [-] Аптечка полная — колоть нечего.")
        elif DRY_RUN:
            out("  [DRY_RUN] Поставил бы: %s" % ", ".join(missing))
            facts.append("Уколы отложены (DRY_RUN): нужны %s." % ", ".join(missing))
        elif "flask" in missing:
            out("  [!!] В этом питоне нет даже flask, но панель жива — значит, это")
            out("      НЕ тот питон, на котором работает панель. Ставить не буду,")
            out("      чтобы не сыпать мусор в чужой питон. Пришли лог — найдём настоящий.")
            facts.append("Питон дома, похоже, найден неверно (нет flask) — уколы отменены.")
        else:
            for pkg in [p for p in LIGHT_PKGS if p in missing]:
                if pip_install(py, pkg, []):
                    installed.append(pkg)
            hm = [p for p in HEAVY_PKGS if p in missing]
            if hm:
                if HEAVY_MODE:
                    for pkg in hm:
                        if pip_install(py, pkg, HEAVY_PKGS[pkg]):
                            installed.append(pkg)
                else:
                    out("  [--] Тяжёлые пакеты не ставлю (без --heavy): %s" % ", ".join(hm))
                    out("      (torch ~200 МБ CPU-сборкой, chromadb ещё тяжелее;")
                    out("       добавь --heavy, если они сейчас правда нужны)")
            if installed:
                out("  Перепроверка после уколов:")
                st2, txt2 = run_py(py, AUDIT_SNIPPET, timeout=300)
                for ln in txt2.splitlines():
                    if any(p in ln for p in installed):
                        out("    " + ln.strip())
                facts.append("Поставлены пакеты: %s." % ", ".join(installed))
            elif missing:
                facts.append("Ничего не поставлено (не хватало: %s) — см. Шаг 3." % ", ".join(missing))
    except Exception as ex:
        out("  [!!] шаг сорвался: %r — иду дальше" % ex)

    # ---------- Шаг 4. Прививка requirements.txt ----------
    try:
        hdr("Шаг 4. Прививка requirements.txt")
        reqp = ROOT / "requirements.txt"
        existed = reqp.exists()
        old_text, old_enc = "", "utf-8"
        if existed:
            old_text, old_enc = read_smart(reqp)
            if old_text is None:
                old_text, old_enc = "", "utf-8"
            out("  Файл есть: %s (%d строк)" % (reqp, len(old_text.splitlines())))
        else:
            out("  Файла не было — создам новый.")
        names = set()
        for ln in (old_text or "").splitlines():
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            nm = re.split(r"[=<>~!\s\[\];]", s, 1)[0].strip().lower()
            if nm:
                names.add(nm)
        need = [p for p in CANON_REQ if p not in names]
        if not need:
            out("  [-] Все нужные пакеты уже вписаны — прививка на месте.")
            facts.append("requirements.txt уже полный.")
        else:
            out("  Не хватает записей: %s" % ", ".join(need))
            if DRY_RUN:
                out("  [DRY_RUN] Вписал бы их, но файл не трогаю.")
                facts.append("Прививка отложена (DRY_RUN): в requirements.txt не хватает %s." % ", ".join(need))
            else:
                bdir.mkdir(parents=True, exist_ok=True)
                if existed:
                    try:
                        shutil.copy2(reqp, bdir / "requirements.txt")
                        out("  старая копия: %s" % (bdir / "requirements.txt"))
                    except Exception:
                        pass
                head = (old_text or "").rstrip("\r\n") or \
                    "# Зависимости дома Марфы (ставить: pip install -r requirements.txt)"
                new_text = head + "\n\n# --- repair7 %s: страховка от обновлений системы ---\n" % TS
                for p in need:
                    new_text += p + REQ_COMMENTS.get(p, "") + "\n"
                try:
                    write_smart(reqp, new_text, old_enc)
                    out("  [OK] вписано +%d: %s" % (len(need), ", ".join(need)))
                    out("  Теперь requirements.txt выглядит так:")
                    for ln in new_text.splitlines():
                        out("    | " + ln)
                    facts.append("requirements.txt пополнен: +%s." % ", ".join(need))
                except Exception as ex:
                    out("  [!!] не записался: %s" % ex)
    except Exception as ex:
        out("  [!!] шаг сорвался: %r — иду дальше" % ex)

    # ---------- Шаг 5. Уши ----------
    ears_state, guard_verdict, brain_healthy = "?", "?", "?"
    try:
        hdr("Шаг 5. Уши: sounddevice и микрофоны")
        ear_ok = False
        st, txt = run_py(py, EARS_SNIPPET, timeout=180)
        if st == 0:
            ear_ok = True
            out("  [OK] sounddevice жив в питоне дома:")
            for ln in txt.strip().splitlines()[:7]:
                out("    " + ln.strip()[:140])
        else:
            tail = txt.strip().splitlines()[-1][:200] if txt.strip() else "?"
            out("  [!!] sounddevice не поднялся: %s" % tail)

        st, body = probe(PANEL_URL + "/api/status", timeout=6)
        out("  %s/api/status -> HTTP %s" % (PANEL_URL, st if st else "нет ответа"))
        if st == 200:
            out("  тело: %s" % body[:500].replace("\n", " "))
            try:
                j = json.loads(body)
                e = j.get("ears") or {}
                ears_state = str(e.get("state", "?"))
                out("  уши по мнению панели: state=%s | error=%s | ts=%s"
                    % (e.get("state"), e.get("error"), e.get("ts")))
                g = j.get("guard_audit_verdict")
                if g:
                    guard_verdict = str(g)
                    out("  guard_audit_verdict: %s" % g)
                brain_healthy = str((j.get("brain") or {}).get("healthy"))
            except Exception as ex:
                out("  [!!] тело не разобралось: %r" % ex)

        if ears_state == "no_sounddevice":
            if not ear_ok:
                out("  [--] Панель права: sounddevice так и нет. Сначала чиним его")
                out("      (Шаг 3), перезапуск панели ничего не даст.")
            elif RESTART_PANEL and DRY_RUN:
                out("  [DRY_RUN] Перезапустил бы панель, но осмотр не лечит.")
            elif RESTART_PANEL:
                minor("перезапуск панели (флаг --restart-panel)")
                pcmd = find_panel_command()
                if not pcmd:
                    out("  [!!] Не нашёл команду панели в start-конфигах — НЕ перезапускаю:")
                    out("      я умею только выключить, а включать пришлось бы тебе.")
                    out("      Панель жива — просто перезапусти её обычным способом дома.")
                else:
                    out("  команда панели: %s" % pcmd)
                    pid = pid_on_port(5001)
                    if pid:
                        out("  на порту 5001 сидит PID %s — аккуратно снимаю..." % pid)
                        try:
                            subprocess.run(["taskkill", "/F", "/PID", pid],
                                           capture_output=True, timeout=30)
                        except Exception as ex:
                            out("  [!] taskkill: %s" % ex)
                    else:
                        out("  на порту 5001 никого (панель, видно, уже стоит)")
                    time.sleep(3)
                    proc, msg = start_panel(pcmd, py)
                    out("  " + msg)
                    if proc is not None:
                        out("  жду /api/health (до %d с)..." % PANEL_WAIT)
                        t0 = time.monotonic()
                        last = 0.0
                        up = False
                        while time.monotonic() - t0 < PANEL_WAIT:
                            stx, _ = probe(PANEL_URL + "/api/health", timeout=4)
                            if stx == 200:
                                up = True
                                break
                            if proc.poll() is not None:
                                break
                            el = time.monotonic() - t0
                            if el - last >= 20:
                                out("  ... жду панель: %.0f с из %d" % (el, PANEL_WAIT))
                                last = el
                            time.sleep(4)
                        if up:
                            out("  [OK] панель поднялась за %.0f с" % (time.monotonic() - t0))
                            stx, bodyx = probe(PANEL_URL + "/api/status", timeout=6)
                            if stx == 200:
                                try:
                                    jx = json.loads(bodyx)
                                    ex2 = jx.get("ears") or {}
                                    ears_state = str(ex2.get("state", "?"))
                                    out("  уши теперь: state=%s | ts=%s"
                                        % (ex2.get("state"), ex2.get("ts")))
                                    brain_healthy = str((jx.get("brain") or {}).get("healthy"))
                                    out("  мозг глазами панели: healthy=%s" % brain_healthy)
                                    if jx.get("guard_audit_verdict"):
                                        guard_verdict = str(jx.get("guard_audit_verdict"))
                                except Exception:
                                    pass
                            facts.append("Панель перезапущена; уши: state=%s." % ears_state)
                        else:
                            out("  [!!] панель не ответила за %d с. Подними её обычным" % PANEL_WAIT)
                            out("      способом дома, команда такая:")
                            out("        %s" % pcmd)
                            facts.append("Панель после перезапуска не ответила — подними руками.")
            else:
                out("  [--] sounddevice уже стоит, но панель его ещё не увидела: уши")
                out("      просыпаются при старте панели. Запусти ещё раз с флагом:")
                out("        python marfa_repair7.py --restart-panel")
        else:
            out("  [OK] с ушами, похоже, порядок (state=%s)" % ears_state)
        if ears_state != "no_sounddevice":
            facts.append("Уши: панель видит их как «%s»." % ears_state)
    except Exception as ex:
        out("  [!!] шаг сорвался: %r — иду дальше" % ex)

    # ---------- Шаг 6. Страж: только осмотр ----------
    try:
        hdr("Шаг 6. Страж (TAMPERED): только осмотр, без прикосновений")
        out("  Почему страж кричит: он следит за файлами дома, а мы честно меняли")
        out("  движок (52 файла) и конфиги — плюс само обновление системы до нас.")
        out("  Отключать не будем: переснимем отпечатки, чтобы он признал новый")
        out("  череп родным. Сегодня только смотрю, где страж живёт.")
        SKIP = {"venv", ".venv", "site-packages", "__pycache__", ".git", "logs",
                "backup", "models", "_trash", "node_modules", "downloads",
                "llama.cpp", "llama-cuda", "llama-vulkan"}
        GUARD_EXT = {".py", ".json", ".bat", ".cmd", ".ps1", ".psm1", ".md", ".txt", ".ini"}
        hits = 0
        scanned = 0
        capped = False
        for dirpath, dirnames, filenames in os.walk(ROOT):
            dirnames[:] = [d for d in dirnames
                           if d.lower() not in SKIP and "source code" not in d.lower()]
            for f in filenames:
                if capped:
                    break
                if os.path.splitext(f)[1].lower() not in GUARD_EXT:
                    continue
                if f.lower().startswith("marfa_repair"):
                    continue
                p = Path(dirpath) / f
                try:
                    if p.stat().st_size > 2000000:
                        continue
                except Exception:
                    continue
                scanned += 1
                if scanned > 3000:
                    out("  (просмотрел 3000 файлов — хватит, дом большой)")
                    capped = True
                    break
                text, _ = read_smart(p)
                if not text:
                    continue
                for i, ln in enumerate(text.splitlines(), 1):
                    lo = ln.lower()
                    if "guard" in lo or "tamper" in lo:
                        hits += 1
                        try:
                            rel = p.relative_to(ROOT)
                        except Exception:
                            rel = p
                        out("  %s:%d: %s" % (rel, i, ln.strip()[:200]))
                        if hits >= 25:
                            out("  (дальше совпадения не печатаю)")
                            capped = True
                            break
        out("  просмотрено файлов: %d, строк-упоминаний стража: %d" % (scanned, hits))
        minor("файлы-кандидаты на отпечатки (baseline/хэши)")
        found = 0
        seen = set()
        for pat in ("*guard*", "*baseline*", "*hash*", "*.sha256", "*.sig"):
            for p in list(ROOT.glob(pat)) + list(ROOT.glob("*/%s" % pat)):
                if p in seen or not p.is_file():
                    continue
                seen.add(p)
                found += 1
                try:
                    sz = hsize(p.stat().st_size)
                except Exception:
                    sz = "?"
                out("    %s (%s)" % (p.relative_to(ROOT), sz))
                if found >= 15:
                    break
        if not found:
            out("    (по имени не нашлось — посмотрим упоминания из шага выше)")
        minor("щупы панели (только чтение)")
        for ep in ("/api/guard", "/api/guard/status"):
            st, body = probe(PANEL_URL + ep, timeout=8)
            line = "  GET %s -> HTTP %s" % (ep, st if st else "нет ответа")
            if st and st != 404 and body.strip():
                line += " | %s" % body.strip().replace("\n", " ")[:150]
            out(line)
        out("")
        out("  [--] Ничего у стража не менял. Что нашлось — в логе; в следующем круге")
        out("      переснимем отпечатки, и TAMPERED сменится на спокойствие.")
        facts.append("Страж: вердикт панели %s; осмотр сделан (%d файлов просмотрено,"
                     " %d упоминаний) — переснимем отпечатки в следующем круге."
                     % (guard_verdict, scanned, hits))
    except Exception as ex:
        out("  [!!] шаг сорвался: %r — иду дальше" % ex)

    # ---------- Вердикт ----------
    hdr("ВЕРДИКТ")
    i = 1
    for f in facts:
        out("%d) %s" % (i, f))
        i += 1
    out("")
    if DRY_RUN:
        out("Это был осмотр (DRY_RUN). Лечить — запустить без MARFA_DRY_RUN/--dry-run.")
    out("Лог сохранён: %s" % (LOGPATH or "не создан (нет прав на logs)"))
    out("Бэкапы этой операции: %s" % bdir)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        out("")
        out("[!] Прервано пользователем.")
    except Exception:
        import traceback
        out("[!!] Непредвиденная ошибка:")
        for line in traceback.format_exc().splitlines():
            out("    " + line)
