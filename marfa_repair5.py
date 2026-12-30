# -*- coding: utf-8 -*-
# marfa_repair5.py — «где модель»: поиск файла мозга и починка.
#
# Почему мозг мёртв (по данным repair3/repair4): llama-server стартует и через
# ~4 секунды выходит с ошибкой "failed to open GGUF file models\Qwen3-30B-A3B-Q4_K_M.gguf
# (No such file or directory)". Файла по этому пути нет. Реальная модель дома,
# по словам владельца: Qwen4-35B-A3B-Uncensored-AD-Q5_K_M.gguf.
#
# Что делает скрипт:
#   1) Инвентаризация всех *.gguf в корне дома; поиск нужной модели: сначала
#      весь дом, потом частые места (Downloads, Desktop, C:\models, D:\models...),
#      потом все жёсткие диски (с таймаутом MARFA_SEARCH_TIMEOUT).
#   2) Читает команду мозга (llama-server) из start_marfa.json (если его нет —
#      ищет в корне *.json/*.bat/*.cmd/*.ps1): порт, -ngl, какая модель в команде,
#      существует ли файл.
#   3) nvidia-smi: сравнивает размер модели с видео-памятью, предупреждает об OOM.
#   4) Правит конфиги: подменяет отсутствующую модель на найденную.
#      Перед правкой каждого файла — backup в backup\repair5_<время>\.
#      После правки JSON проверяется; если сломался — откат из backup.
#   5) Перезапуск мозга: снимает старые llama-server, ждёт MARFA_AUTO_WAIT секунд
#      (вдруг дом поднимет сам), иначе стартует команду сам и ждёт ответа /health
#      до MARFA_BRAIN_WAIT секунд. Мои прежние скрипты marfa_repair*.py не правит.
#   6) Проверяет панель: /api/status и /api/health.
#   7) Пишет вердикт и лог logs\repair5_<время>.log (UTF-8).
#
# Ручки (переменные окружения):
#   MARFA_ROOT=C:\Marfa        — корень дома (по умолчанию папка самого скрипта)
#   MARFA_MODEL=<имя.gguf>     — какую модель ищем (умолчание: Qwen4-35B-A3B-Uncensored-AD-Q5_K_M.gguf)
#   MARFA_DRY_RUN=1            — только показать план, ничего не менять и не стартовать
#   MARFA_AUTO_WAIT=90         — сколько секунд ждать, что дом поднимет мозг сам
#   MARFA_BRAIN_WAIT=600       — сколько секунд ждать загрузки модели
#   MARFA_SEARCH_TIMEOUT=900   — таймаут поиска по дискам, в секундах
#   MARFA_PANEL_URL=http://127.0.0.1:5001
#
# Запуск:  cd /d C:\Marfa && python marfa_repair5.py
# Ничего не удаляет; правки точечные, с backup; админ не нужен.
# Юникод-баг repair4 (падение при выводе в файл) здесь устранён: errors="replace".

import os
import re
import sys
import json
import time
import shlex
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

MODEL_WANT = os.environ.get("MARFA_MODEL", "Qwen4-35B-A3B-Uncensored-AD-Q5_K_M.gguf").strip()
DRY_RUN = os.environ.get("MARFA_DRY_RUN", "0") == "1"
AUTO_WAIT = int(os.environ.get("MARFA_AUTO_WAIT", "90"))
BRAIN_WAIT = int(os.environ.get("MARFA_BRAIN_WAIT", "600"))
SEARCH_TIMEOUT = int(os.environ.get("MARFA_SEARCH_TIMEOUT", "900"))
PANEL_URL = os.environ.get("MARFA_PANEL_URL", "http://127.0.0.1:5001").rstrip("/")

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
LOGPATH = (LOGDIR / ("repair5_%s.log" % TS)) if LOGDIR else None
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
            body = e.read(2000).decode("utf-8", "replace")
        except Exception:
            body = ""
        return e.code, body
    except Exception:
        return None, ""


# ---------------- поиск gguf ----------------

PRUNE_MARFA = {"venv", ".venv", "env", "node_modules", "__pycache__", ".git",
               "site-packages", "backup", "backups", "logs"}
PRUNE_DRIVE = {"windows", "program files", "program files (x86)", "programdata",
               "$recycle.bin", "appdata", "node_modules", "__pycache__", ".git",
               "site-packages", "windows.old", "system volume information",
               "msocache", "recovery", "onedrivetemp", ".cache", "intel"}


def walk_ggufs(base, timeout, prune=None, skip_prefix=None, label="", heartbeat=30):
    found = {}
    t0 = time.monotonic()
    nfiles = 0
    last_beat = t0
    base_s = str(base)
    skip_s = None
    if skip_prefix:
        skip_s = os.path.normcase(str(skip_prefix)).rstrip("\\/") + os.sep
    for dirpath, dirnames, filenames in os.walk(base_s, onerror=None):
        if timeout and (time.monotonic() - t0) > timeout:
            out("[!] Таймаут %.0f с: поиск по %s прерван (MARFA_SEARCH_TIMEOUT)." % (timeout, label or base_s))
            break
        if prune:
            dirnames[:] = [d for d in dirnames if d.lower() not in prune]
        if skip_s:
            dl = os.path.normcase(dirpath).rstrip("\\/")
            if dl == skip_s.rstrip("\\/") or (os.path.normcase(dirpath) + os.sep).startswith(skip_s):
                dirnames[:] = []
                continue
        nfiles += len(filenames)
        now = time.monotonic()
        if heartbeat and (now - last_beat) >= heartbeat:
            out("  ... ищу: просмотрено %d файлов, найдено gguf: %d (%.0f с)" % (nfiles, len(found), now - t0))
            last_beat = now
        for f in filenames:
            if f.lower().endswith(".gguf"):
                p = os.path.join(dirpath, f)
                try:
                    sz = os.path.getsize(p)
                except OSError:
                    sz = -1
                found[os.path.normcase(p)] = (p, sz)
    return found


def quick_dirs():
    dirs = [ROOT / "models", ROOT, ROOT / "llama.cpp" / "models",
            ROOT / "brain", ROOT / "brain" / "models"]
    home = Path(os.path.expanduser("~"))
    dirs += [home / "Downloads", home / "Desktop", home / "Documents",
             home / "models", home / "gguf", home / "llama.cpp" / "models"]
    for s in ("C:\\models", "C:\\gguf", "C:\\AI", "C:\\LLM", "D:\\models",
              "D:\\gguf", "D:\\AI", "D:\\llama.cpp\\models", "E:\\models", "E:\\gguf"):
        dirs.append(Path(s))
    return dirs


def scan_quick(ggufs):
    added = 0
    for d in quick_dirs():
        try:
            if not d.exists() or not d.is_dir():
                continue
            for p in sorted(d.glob("*.gguf")):
                key = os.path.normcase(str(p))
                if key not in ggufs:
                    try:
                        sz = p.stat().st_size
                    except OSError:
                        sz = -1
                    ggufs[key] = (str(p), sz)
                    added += 1
        except Exception:
            continue
    return added


def fixed_drives():
    drives = []
    if not IS_WIN:
        return drives
    try:
        import ctypes
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        for i in range(26):
            if (mask >> i) & 1:
                drv = "%s:\\" % chr(65 + i)
                if ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(drv)) == 3:
                    drives.append(drv)
    except Exception as ex:
        out("[!] Не смог получить список дисков: %s" % ex)
    return drives


def score_name(name, want_lower):
    n = name.lower()
    if n == want_lower:
        return 100
    s = 0
    for t in ("qwen4", "35b", "a3b", "q5_k_m", "uncensored"):
        if t in n:
            s += 2
    for bad in ("qwen3", "30b", "q4_k_m"):
        if bad in n:
            s -= 6
    return s


def pick_model(ggufs):
    want = MODEL_WANT.lower()
    scored = []
    for key in ggufs:
        p, sz = ggufs[key]
        s = score_name(os.path.basename(p), want)
        if s > 0:
            scored.append((s, os.path.basename(p), p, sz))
    if not scored:
        return None, []
    scored.sort(key=lambda x: (-x[0], x[1].lower()))
    top = scored[0][0]
    group = [x for x in scored if x[0] == top]
    if top >= 100:
        return group[0], scored[1:]
    if len(group) == 1 and top >= 6:
        return group[0], scored[1:]
    return None, scored


# ---------------- конфиги и команда мозга ----------------

TEXT_EXT = {".json", ".bat", ".cmd", ".ps1", ".py", ".txt", ".ini",
            ".yaml", ".yml", ".cfg", ".conf"}
PRUNE_SCAN = {"venv", ".venv", "env", "node_modules", "__pycache__", ".git",
              "site-packages", "backup", "backups", "models", "logs",
              ".idea", ".vscode"}
GGUF_TOKEN_RE = re.compile(r'"([^"]+\.gguf)"|(\S+\.gguf)', re.I)


def read_smart(p):
    """Читает файл, сохраняя кодировку. Возвращает (text, enc) или (None, None)."""
    try:
        raw = p.read_bytes()
    except Exception:
        return None, None
    if raw[:3] == b"\xef\xbb\xbf":
        cand = ["utf-8-sig", "cp1251"]
    else:
        cand = ["utf-8", "cp1251"]
    for enc in cand:
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return None, None


def write_smart(p, text, enc):
    with open(p, "w", encoding=enc, newline="") as f:
        f.write(text)


def gguf_tokens(text):
    toks = []
    for m in GGUF_TOKEN_RE.finditer(text):
        t = (m.group(1) or m.group(2) or "").strip().strip('"').rstrip(",;")
        if t.lower().endswith(".gguf") and t not in toks:
            toks.append(t)
    return toks


def token_path(t):
    p = Path(t)
    if not p.is_absolute():
        p = ROOT / t
    return p


def base_name(tok):
    """Имя файла из пути-токена конфига, независимо от \\ или / (и от ОС)."""
    t = str(tok).replace("\\", "/").rstrip("/")
    return t.split("/")[-1] if t else t


def scan_refs(max_files=4000):
    hits = []
    scanned = 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames
                       if d.lower() not in PRUNE_SCAN and "source code" not in d.lower()]
        for f in filenames:
            if os.path.splitext(f)[1].lower() not in TEXT_EXT:
                continue
            p = Path(dirpath) / f
            try:
                if p.stat().st_size > 2000000:
                    continue
            except OSError:
                continue
            scanned += 1
            if scanned > max_files:
                out("[!] Скан конфигов прерван: больше %d файлов." % max_files)
                return hits, scanned
            text, enc = read_smart(p)
            if text is None:
                continue
            tl = text.lower()
            has_server = "llama-server" in tl
            toks = gguf_tokens(text)
            missing = [t for t in toks if not token_path(t).exists()]
            if has_server or missing:
                hits.append({"file": p, "enc": enc, "text": text,
                             "tokens": toks, "missing": missing,
                             "has_server": has_server})
    return hits, scanned


def json_llama_hits(obj, path=(), container=None):
    res = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            res += json_llama_hits(v, path + (str(k),), obj)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            res += json_llama_hits(v, path + ("[%d]" % i,), obj)
    elif isinstance(obj, str) and "llama-server" in obj.lower():
        res.append((path, container, obj))
    return res


def find_brain_cmd(hits):
    best = None  # (score, file, cmd, path)
    for h in hits:
        p = h["file"]
        ext = p.suffix.lower()
        if ext == ".json":
            try:
                data = json.loads(h["text"])
            except Exception:
                continue
            found = json_llama_hits(data)
            if not found:
                continue
            for path_t, container, val in found:
                score = 1
                j = "/".join(path_t).lower()
                if "brain" in j:
                    score += 10
                if "start" in p.name.lower():
                    score += 5
                if isinstance(container, list):
                    cmd = " ".join(str(x) for x in container)
                else:
                    cmd = val
                if best is None or score > best[0]:
                    best = (score, p, cmd, path_t)
        elif ext in (".bat", ".cmd", ".ps1"):
            for line in h["text"].splitlines():
                if "llama-server" in line.lower():
                    if best is None:
                        best = (0, p, line.strip(), ("bat",))
                    break
    if best:
        return best[1], best[2], best[3]
    return None, None, None


def split_cmd(s):
    try:
        parts = shlex.split(s, posix=False)
    except ValueError:
        parts = s.split()
    return [x.strip('"').strip("'") for x in parts if x.strip()]


def extract_ports(cmd):
    m = re.search(r"(?:--port|-port)[ =]+(\d+)", cmd) or re.search(r"(?:--port|-port)=(\d+)", cmd)
    if m:
        return [int(m.group(1))]
    return [8080, 8082]


def extract_ngl(cmd):
    m = re.search(r"(?:-ngl|--n-gpu-layers)[ =]+(-?\d+)", cmd) or \
        re.search(r"(?:-ngl|--n-gpu-layers)=(-?\d+)", cmd)
    return int(m.group(1)) if m else None


def model_token_from_cmd(cmd):
    parts = split_cmd(cmd)
    for flag in ("-m", "--model", "--model-path", "-model"):
        for i, x in enumerate(parts):
            if x.lower() == flag.lower() and i + 1 < len(parts):
                return parts[i + 1]
    toks = gguf_tokens(cmd)
    return toks[0] if toks else None


def new_token_for(path_or_none):
    """Токен пути для конфигов: относительный, если внутри дома, иначе абсолютный."""
    if path_or_none is None:
        return os.path.join("models", MODEL_WANT)
    try:
        rel = os.path.relpath(str(path_or_none), str(ROOT))
    except Exception:
        return os.path.abspath(str(path_or_none))
    if rel.startswith(".."):
        return os.path.abspath(str(path_or_none))
    return rel


def build_plan(hits, brain_src, old_token, new_token):
    old_base = base_name(old_token)
    new_base = base_name(new_token)
    styles = [
        (old_token, new_token),
        (old_token.replace("\\", "\\\\"), new_token.replace("\\", "\\\\")),
        (old_token.replace("\\", "/"), new_token.replace("\\", "/")),
    ]
    plan = []
    skipped = []
    for h in hits:
        p = h["file"]
        if p.name.lower().startswith("marfa_repair"):
            skipped.append(p.name)
            continue
        if old_base.lower() not in h["text"].lower():
            continue
        pairs = list(styles) if (brain_src is not None and p == brain_src) else []
        pairs.append((old_base, new_base))
        plan.append({"file": p, "enc": h["enc"], "text": h["text"], "pairs": pairs})
    return plan, skipped


def apply_plan(plan):
    bdir = ROOT / "backup" / ("repair5_" + TS)
    try:
        bdir.mkdir(parents=True, exist_ok=True)
    except Exception as ex:
        out("[!] Не смог создать папку backup (%s): правки без отката." % ex)
    changed = []
    for item in plan:
        p = item["file"]
        dest = bdir / p.name
        n = 1
        while dest.exists():
            dest = bdir / ("%d__%s" % (n, p.name))
            n += 1
        try:
            shutil.copy2(p, dest)
            item["bak"] = dest
        except Exception as ex:
            out("  [!] backup %s не сделан: %s" % (p.name, ex))
        txt = item["text"]
        total = 0
        for old, new in item["pairs"]:
            if not old or old == new:
                continue
            c = txt.count(old)
            if c:
                txt = txt.replace(old, new)
                total += c
        if not total:
            continue
        ok = True
        if p.suffix.lower() == ".json":
            try:
                json.loads(txt)
            except Exception as ex:
                ok = False
                out("  [!!] %s: после правки JSON сломан (%s) — откат." % (p.name, ex))
                if item.get("bak"):
                    try:
                        shutil.copy2(item["bak"], p)
                    except Exception:
                        pass
        if ok:
            try:
                write_smart(p, txt, item["enc"] or "utf-8")
                try:
                    show = str(p.relative_to(ROOT))
                except Exception:
                    show = str(p)
                out("  [OK] %s: замен %d" % (show, total))
                changed.append((p, total))
            except Exception as ex:
                out("  [!!] %s: не записан (%s)" % (p.name, ex))
    return changed, bdir


def refresh_cmd(brain_src):
    text, enc = read_smart(brain_src)
    if text is None:
        return None
    h = {"file": brain_src, "enc": enc, "text": text, "tokens": [],
         "missing": [], "has_server": True}
    _src, cmd, _path = find_brain_cmd([h])
    return cmd


# ---------------- процессы, старт, ожидание ----------------

def llama_running():
    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq llama-server.exe"],
                           capture_output=True, timeout=10)
        return (b"llama-server" in r.stdout)
    except Exception:
        return None


def kill_llama(image_names):
    names = []
    for n in image_names:
        if n and n.lower() not in [x.lower() for x in names]:
            names.append(n)
    if "llama-server.exe" not in [x.lower() for x in names]:
        names.append("llama-server.exe")
    for img in names:
        try:
            r = subprocess.run(["taskkill", "/F", "/IM", img],
                               capture_output=True, timeout=20)
            if r.returncode == 0:
                out("  [OK] снят процесс %s" % img)
            else:
                out("  %s не был запущен (или не найден)" % img)
        except FileNotFoundError:
            out("  [!] taskkill недоступен (это не Windows) — пропуск.")
            return
        except Exception as ex:
            out("  [!] taskkill %s: %s" % (img, ex))


def start_brain(cmd):
    parts = split_cmd(cmd)
    if not parts:
        return None, "пустая команда"
    exe = parts[0]
    if exe.lower() in ("start", "cmd", "cmd.exe", "powershell", "powershell.exe",
                       "pwsh", "pwsh.exe"):
        return None, ("составная команда (%s ...): конфиг поправлен, но стартуйте дом "
                      "его обычной кнопкой/скриптом" % exe)
    p = Path(exe)
    if not p.is_absolute():
        which = shutil.which(exe)
        cands = []
        if which:
            cands.append(Path(which))
        cands.append(ROOT / exe)
        cands.append(Path(exe))
        p = None
        for c in cands:
            try:
                if c.exists():
                    p = c
                    break
            except Exception:
                pass
        if p is None:
            return None, "не нашёл исполнимый файл: %s" % exe
    if not p.exists():
        return None, "не нашёл исполнимый файл: %s" % exe
    logp = (LOGDIR / ("llama_start_%s.log" % TS)) if LOGDIR else None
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
    return proc, "запущено: %s (лог: %s)" % (p, logp if logp else "-")


def wait_health(ports, seconds, proc=None, note="мозг"):
    t0 = time.monotonic()
    last = 0.0
    while True:
        for pt in ports:
            st, body = probe("http://127.0.0.1:%d/health" % pt, timeout=3)
            if st == 200:
                return "up", pt, body
        if proc is not None and proc.poll() is not None:
            return "dead", None, ""
        el = time.monotonic() - t0
        if el >= seconds:
            if proc is not None and proc.poll() is None:
                return "timeout_alive", None, ""
            return "timeout", None, ""
        if el - last >= 20:
            out("  ... жду %s: %.0f с из %.0f" % (note, el, seconds))
            last = el
        time.sleep(4)


def brain_up(ports):
    for pt in (ports or []):
        st, body = probe("http://127.0.0.1:%d/health" % pt, timeout=3)
        if st == 200:
            return pt, body
    return None, ""


def child_log_tail(n=25):
    if not LOGDIR:
        return
    logp = LOGDIR / ("llama_start_%s.log" % TS)
    if not logp.exists():
        return
    try:
        data = logp.read_bytes().decode("utf-8", "replace").splitlines()
    except Exception:
        return
    out("  Последние строки лога llama-server:")
    for line in data[-n:]:
        out("    " + line[:160])


def gpu_report():
    info = {}
    if not shutil.which("nvidia-smi"):
        out("  nvidia-smi не найден (не NVIDIA или нет в PATH) — пропуск.")
        return info
    try:
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.free",
             "--format=csv,noheader,nounits"],
            capture_output=True, timeout=15)
        txt = r.stdout.decode("utf-8", "replace").strip()
        for line in txt.splitlines():
            out("  GPU: %s" % line)
            parts = [x.strip() for x in line.split(",")]
            if len(parts) >= 3:
                try:
                    info["total"] = info.get("total", 0) + int(parts[1])
                    info["free"] = info.get("free", 0) + int(parts[2])
                except ValueError:
                    pass
    except Exception as ex:
        out("  [!] nvidia-smi: %s" % ex)
    return info


def panel_check():
    res = {}
    for ep in ("/api/status", "/api/health"):
        st, body = probe(PANEL_URL + ep, timeout=5)
        res[ep] = st
        out("  %s%s -> HTTP %s" % (PANEL_URL, ep, st if st else "нет ответа"))
        if ep == "/api/status" and st == 200:
            out("  тело: %s" % body[:500].replace("\n", " "))
    return res


# ---------------- главный сценарий ----------------

def main():
    facts = []
    out("marfa_repair5 — «где модель»: поиск мозга и починка")
    out("Время: %s | система: %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), sys.platform))
    out("Дом: %s" % ROOT)
    out("Ручки: MODEL=%s | DRY_RUN=%d | AUTO_WAIT=%d | BRAIN_WAIT=%d | SEARCH_TIMEOUT=%d | PANEL=%s"
        % (MODEL_WANT, 1 if DRY_RUN else 0, AUTO_WAIT, BRAIN_WAIT, SEARCH_TIMEOUT, PANEL_URL))
    if LOGPATH:
        out("Лог: %s" % LOGPATH)
    if not IS_WIN:
        out("(это не Windows: шаги с taskkill/tasklist/дисками/GPU будут мягко пропущены)")

    # ---------- Шаг 1: где модели ----------
    hdr("Шаг 1. Где лежат модели (*.gguf)")
    ggufs = walk_ggufs(ROOT, timeout=180, prune=PRUNE_MARFA, label=str(ROOT))
    out("В доме найдено gguf: %d" % len(ggufs))
    for p, sz in sorted(ggufs.values(), key=lambda x: -(x[1] or 0))[:25]:
        try:
            show = os.path.relpath(p, str(ROOT))
        except Exception:
            show = p
        out("  %s — %s" % (show, hsize(sz)))

    chosen, others = (None, [])
    if ggufs:
        chosen, others = pick_model(ggufs)
    if not chosen:
        minor("Модели в доме нет — смотрю частые места")
        added = scan_quick(ggufs)
        out("Добавлено из частых мест: %d" % added)
        if ggufs:
            chosen, others = pick_model(ggufs)
    if not chosen:
        minor("Ищу по всем жёстким дискам (до %d с)" % SEARCH_TIMEOUT)
        t_all = time.monotonic()
        for drv in fixed_drives():
            left = SEARCH_TIMEOUT - (time.monotonic() - t_all)
            if left <= 5:
                out("[!] Бюджет поиска исчерпан.")
                break
            out("Диск %s ..." % drv)
            got = walk_ggufs(drv, timeout=int(left), prune=PRUNE_DRIVE,
                             skip_prefix=ROOT, label=drv)
            for k in got:
                ggufs.setdefault(k, got[k])
            chosen, others = pick_model(ggufs)
            if chosen:
                break
    if chosen:
        out("")
        out("Выбранная модель: %s (%s)" % (chosen[2], hsize(chosen[3])))
        facts.append("Модель найдена: %s (%s)" % (chosen[2], hsize(chosen[3])))
        if 0 < chosen[3] < 15 * 1024 ** 3:
            out("[!] Файл подозрительно мал для 35B Q5_K_M (нужно ~23-26 ГБ): "
                "возможно, загрузка оборвалась.")
            facts.append("ВНИМАНИЕ: размер файла мал (%s) — возможно, надо докачать." % hsize(chosen[3]))
    else:
        out("")
        if others:
            out("Точного совпадения нет, кандидаты неоднозначны:")
            for s, name, p, sz in others[:10]:
                out("  %s — %s (совпадение %d)" % (p, hsize(sz), s))
            facts.append("Модель не выбрана: кандидаты неоднозначны — задайте MARFA_MODEL.")
        else:
            out("Файл %s нигде не найден." % MODEL_WANT)
            facts.append("Модель не найдена на дисках.")

    # ---------- Шаг 2: команда мозга ----------
    hdr("Шаг 2. Что хочет мозг (команда из конфигов)")
    hits, scanned = scan_refs()
    out("Просмотрено конфигов/скриптов: %d, интересных: %d" % (scanned, len(hits)))
    brain_src, brain_cmd, brain_path = find_brain_cmd(hits)
    brain_cmd = brain_cmd or ""
    if not brain_src:
        out("[!!] Команду мозга (llama-server) в конфигах дома не нашёл.")
        facts.append("Команда мозга не найдена — пришлите мне список файлов корня дома.")
    else:
        out("Источник: %s (поле: %s)" % (brain_src, "/".join(brain_path) if brain_path else "-"))
        out("Команда: %s" % brain_cmd)
    ports = extract_ports(brain_cmd) if brain_cmd else [8080, 8082]
    ngl = extract_ngl(brain_cmd) if brain_cmd else None
    if brain_cmd:
        out("Порт: %s | -ngl: %s" % (ports, ngl if ngl is not None else "?"))

    old_token = None
    if brain_cmd:
        mtok = model_token_from_cmd(brain_cmd)
        if mtok:
            exists = token_path(mtok).exists()
            out("Модель в команде: %s — %s" % (mtok, "файл ЕСТЬ" if exists else "файла НЕТ"))
            if not exists:
                old_token = mtok
                facts.append("Причина смерти мозга: в команде модель «%s», файла нет." % mtok)
        else:
            out("[!!] В команде мозга не нашёл .gguf — пришлите команду мне.")
    if old_token:
        oldb = base_name(old_token).lower()
        for p, sz in ggufs.values():
            if base_name(p).lower() == oldb:
                out("Кстати: старая модель нашлась тут: %s (%s)" % (p, hsize(sz)))
                facts.append("Старая модель существует: %s" % p)
                break

    up_pt, _ = brain_up(ports) if ports else (None, "")
    if up_pt:
        out("Мозг УЖЕ отвечает на порту %s." % up_pt)
        facts.append("Мозг уже был жив до правок (порт %s)." % up_pt)

    # ---------- Шаг 3: видео-память ----------
    hdr("Шаг 3. Видео-память и размер модели")
    gpu = gpu_report()
    model_size = chosen[3] if chosen else None
    if gpu and model_size:
        free_b = gpu.get("free", 0) * 1024 * 1024
        if ngl is not None and ngl >= 90 and model_size > free_b:
            out("[!] Риск OOM: -ngl=%s гонит всю модель на GPU, файл %s > свободно %s."
                % (ngl, hsize(model_size), hsize(free_b)))
            facts.append("Риск OOM: модель больше свободной VRAM — возможно, снизить -ngl.")
        elif ngl is None:
            out("  (в команде нет -ngl: llama.cpp сам решает, сколько слоёв влезет)")

    # ---------- Шаг 4: правка конфигов ----------
    hdr("Шаг 4. Сверка и правка конфигов")
    plan = []
    skipped = []
    new_tok = None
    if brain_src and old_token:
        new_tok = new_token_for(chosen[2] if chosen else None)
        out("Замена: «%s»  ->  «%s»" % (old_token, new_tok))
        plan, skipped = build_plan(hits, brain_src, old_token, new_tok)
        for item in plan:
            try:
                show = str(item["file"].relative_to(ROOT))
            except Exception:
                show = str(item["file"])
            out("  правка: %s" % show)
        if skipped:
            out("  пропущены (мои прежние скрипты, их не трогаю): %s" % ", ".join(sorted(set(skipped))))
        if not plan:
            out("  (файлов с упоминанием старой модели не нашлось)")
        facts.append("Конфиги: «%s» -> «%s»." % (base_name(old_token), base_name(new_tok)))
    elif brain_src and not old_token:
        out("В команде мозга модель уже существует — правки не нужны.")
    else:
        out("Правки пропускаю: нет команды мозга или нет отсутствующей модели.")

    changed = []
    bdir = None
    if DRY_RUN:
        out("DRY_RUN=1: показал план, ничего не меняю и не стартую.")
    elif plan:
        out("Правлю (backup: %s):" % (ROOT / "backup" / ("repair5_" + TS)))
        changed, bdir = apply_plan(plan)
        out("Изменено файлов: %d" % len(changed))
        if changed:
            facts.append("Изменено файлов: %d (backup: %s)." % (len(changed), bdir))

    # после правки перечитываем команду мозга из исправленного файла
    if changed and brain_src:
        cmd2 = refresh_cmd(brain_src)
        if cmd2:
            brain_cmd = cmd2
            out("")
            out("Команда мозга после правки: %s" % brain_cmd)
            ports = extract_ports(brain_cmd)

    # ---------- Шаг 5: перезапуск мозга ----------
    hdr("Шаг 5. Перезапуск мозга")
    if DRY_RUN:
        out("Пропуск (DRY_RUN=1).")
    elif not brain_cmd:
        out("Пропуск: команды мозга нет.")
    else:
        mtok_now = model_token_from_cmd(brain_cmd)
        can_restart = (mtok_now is not None and token_path(mtok_now).exists())
        was_up = brain_up(ports)
        if was_up and was_up[0]:
            out("Мозг уже отвечает на порту %s — не трогаю." % was_up[0])
        elif not can_restart:
            out("Файл модели «%s» на месте не найден — старт не имеет смысла." % (mtok_now or "?"))
            out("Положите %s в %s и перезапустите дом (или этот скрипт)." % (MODEL_WANT, ROOT / "models"))
            facts.append("Модели нет на диске — конфиг поправлен, жду файл.")
        else:
            r = llama_running()
            if r is True:
                out("Сейчас llama-server запущен (будет снят, чтобы стартовать начисто).")
            elif r is False:
                out("llama-server сейчас не запущен.")
            img = base_name(split_cmd(brain_cmd)[0]) if brain_cmd else None
            kill_llama([img] if img else [])
            time.sleep(2)
            out("")
            out("Жду до %d с: вдруг дом поднимет мозг сам..." % AUTO_WAIT)
            t0a = time.monotonic()
            saw = None
            state, pt, body = "timeout", None, ""
            while time.monotonic() - t0a < AUTO_WAIT:
                state, pt, body = wait_health(ports, 5, note="авто-подъёма")
                if state == "up":
                    break
                rr = llama_running()
                if rr is True:
                    saw = True
                elif rr is False and saw is not True and (time.monotonic() - t0a) > 20:
                    out("  Никто не запускает llama-server — стартую сам.")
                    break
            if state == "up":
                out("[OK] Мозг поднялся (порт %s) — похоже, дом поднял его сам." % pt)
                facts.append("Мозг жив на порту %s." % pt)
            else:
                proc, msg = start_brain(brain_cmd)
                out(msg)
                if proc is None:
                    facts.append("Ручной старт не удался: %s" % msg)
                else:
                    out("Жду загрузки модели (до %d с)..." % BRAIN_WAIT)
                    state, pt, body = wait_health(ports, BRAIN_WAIT, proc=proc, note="загрузки модели")
                    if state == "up":
                        mid = ""
                        st2, body2 = probe("http://127.0.0.1:%d/v1/models" % pt, timeout=5)
                        if st2 == 200:
                            try:
                                j = json.loads(body2)
                                d = j.get("data") or [{}]
                                mid = str(d[0].get("id", ""))
                            except Exception:
                                mid = ""
                        out("[OK] МОЗГ ЖИВ: порт %s, модель: %s" % (pt, mid or "?"))
                        facts.append("Мозг жив: порт %s, модель %s." % (pt, mid or "?"))
                    elif state == "timeout_alive":
                        tail = (LOGDIR / ("llama_start_%s.log" % TS)) if LOGDIR else None
                        out("[!] Процесс жив, но за %d с не ответил — модель большая; "
                            "подождите и гляньте лог %s" % (BRAIN_WAIT, tail if tail else "-"))
                        facts.append("Мозг грузится дольше %d с — ждём." % BRAIN_WAIT)
                    else:
                        out("[!!] Мозг не поднялся (%s)." % state)
                        child_log_tail()
                        facts.append("Мозг не поднялся (%s) — смотрите хвост лога выше." % state)

    # ---------- Шаг 6: панель ----------
    hdr("Шаг 6. Панель %s" % PANEL_URL)
    pres = panel_check()
    if pres.get("/api/status") == 200:
        facts.append("Панель отвечает 200 на /api/status.")
    else:
        facts.append("Панель не отвечает (/api/status -> %s)." % pres.get("/api/status"))

    # ---------- Вердикт ----------
    hdr("ВЕРДИКТ")
    i = 1
    for f in facts:
        out("%d) %s" % (i, f))
        i += 1
    out("")
    if DRY_RUN:
        out("Это был осмотр (DRY_RUN=1). Чтобы лечить: запустите без MARFA_DRY_RUN.")
    if not chosen and not DRY_RUN and new_tok:
        out("Что дальше: положите файл %s в %s, затем перезапустите дом "
            "или снова запустите этот скрипт." % (MODEL_WANT, ROOT / "models"))
    out("Лог сохранён: %s" % (LOGPATH or "не создан (нет прав на logs)"))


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
