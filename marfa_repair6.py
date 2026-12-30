# -*- coding: utf-8 -*-
# marfa_repair6.py — «пересадка черепа»: обновление движка llama.cpp.
#
# Почему мозг мёртв (по данным repair5): файл модели нашёлся, путь поправили,
# но llama-server упал с "error loading model vocabulary: unknown pre-tokenizer
# type: 'qwen4'" за 0.24 секунды. Это не память и не диск: сборка llama.cpp в доме
# старше, чем формат Qwen4, и просто не знает его словарь. Лечится обновлением
# движка: свежие сборки llama.cpp уже поддерживают Qwen4-35B-A3B.
#
# Что делает скрипт:
#   1) Показывает версию текущего llama-server.exe и ищет другие llama-server.exe /
#      llama.exe в доме (вдруг новее уже лежит где-то рядом).
#   2) Спрашивает GitHub, какая ночная сборка llama.cpp сейчас свежая
#      (latest -> nightly-tag.txt -> bXXXXX), и качает официальный Windows-билд.
#      По умолчанию CPU-сборка: у мозга -ngl 0 (видеокарта не используется),
#      а GTX 1060 6GB для 40-гигабайтовой модели всё равно мала. CUDA не качаем.
#   3) Бэкапит старые бинарники в backup\repair6_<время>\oldbin и подменяет
#      новыми (llama-server.exe и все библиотеки .dll).
#   4) Если в новой сборке нет привычного llama-server.exe, а только новый
#      llama.exe с подкомандой serve — правит команду мозга в конфигах
#      (с бэкапом, точечно: только строки с вызовом движка).
#   5) Перезапускает мозг командой из start_marfa.json и ждёт /health
#      до MARFA_BRAIN_WAIT секунд. Если упал — читает хвост лога и ставит
#      диагноз (формат / флаг / память / путь / dll).
#   6) Если сети нет или обновление не вышло, а задан MARFA_FALLBACK_MODEL —
#      переключает дом на запасную модель (например Qwen3-8B-Q4_K_M.gguf)
#      и перезапускает: мозг слабее, но дом живой, пока качаем движок.
#   7) Проверяет панель и пишет вердикт; лог — logs\repair6_<время>.log (UTF-8).
#
# Ручки (переменные окружения):
#   MARFA_ROOT=C:\Marfa          — корень дома (умолчание: папка самого скрипта)
#   MARFA_DRY_RUN=1              — только осмотр и план: не качать, не менять, не стартовать
#   MARFA_AUTO_WAIT=90           — сколько секунд ждать, что дом поднимет мозг сам
#   MARFA_BRAIN_WAIT=900         — сколько секунд ждать загрузки модели (40 ГБ!)
#   MARFA_LLAMA_URL=<...zip>     — прямая ссылка на сборку (обходит опрос GitHub)
#   MARFA_LLAMA_TAG=b13024       — конкретная ночная сборка (если не задан URL)
#   MARFA_PREFER=cpu             — какой бэкенд качать: cpu (умолчание) | avx2 | vulkan | cuda
#   MARFA_FALLBACK_MODEL=<имя.gguf> — запасная модель, если движок обновить не вышло
#   MARFA_DL_TIMEOUT=900         — таймаут скачивания, в секундах
#
# Запуск:  cd /d C:\Marfa && python marfa_repair6.py
# Ничего не удаляет; правки точечные, с backup; админ не нужен.
# Юникод-баг repair4 здесь тоже устранён (errors="replace").

import os
import re
import sys
import json
import time
import shutil
import zipfile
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
AUTO_WAIT = int(os.environ.get("MARFA_AUTO_WAIT", "90"))
BRAIN_WAIT = int(os.environ.get("MARFA_BRAIN_WAIT", "900"))
DL_TIMEOUT = int(os.environ.get("MARFA_DL_TIMEOUT", "900"))
LLAMA_URL = os.environ.get("MARFA_LLAMA_URL", "").strip()
LLAMA_TAG = os.environ.get("MARFA_LLAMA_TAG", "").strip()
PREFER = os.environ.get("MARFA_PREFER", "cpu").strip().lower() or "cpu"
FALLBACK_MODEL = os.environ.get("MARFA_FALLBACK_MODEL", "").strip()
PANEL_URL = os.environ.get("MARFA_PANEL_URL", "http://127.0.0.1:5001").rstrip("/")

GH_API_LATEST = "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"
NIGHTLY_TXT_URL = ("https://github.com/ggml-org/llama.cpp/releases/download/"
                   "v1.1.1/nightly-tag.txt")
KNOWN_TAGS = ["b13024", "b12977"]   # сборки, заведомо знающие qwen4 (подстраховка)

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
LOGPATH = (LOGDIR / ("repair6_%s.log" % TS)) if LOGDIR else None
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


# ---------------- чтение/правка конфигов ----------------

TEXT_EXT = {".json", ".bat", ".cmd", ".ps1", ".py", ".txt", ".ini",
            ".yaml", ".yml", ".cfg", ".conf"}


def read_smart(p):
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


def base_name(tok):
    t = str(tok).replace("\\", "/").rstrip("/")
    return t.split("/")[-1] if t else t


def token_path(t):
    p = Path(t)
    if not p.is_absolute():
        p = ROOT / t
    return p


def split_cmd(s):
    try:
        import shlex
        parts = shlex.split(s, posix=False)
    except Exception:
        parts = s.split()
    return [x.strip('"').strip("'").strip('"') for x in parts if x.strip('"').strip("'").strip('"')]


def extract_ports(cmd):
    m = re.search(r"(?:--port|-port)[ =]+(\d+)", cmd) or re.search(r"(?:--port|-port)=(\d+)", cmd)
    if m:
        return [int(m.group(1))]
    return [8080, 8082]


GGUF_RE = re.compile(r'"([^"]+\.gguf)"|(\S+\.gguf)', re.I)


def model_token_from_cmd(cmd):
    parts = split_cmd(cmd)
    for flag in ("-m", "--model", "--model-path", "-model"):
        for i, x in enumerate(parts):
            if x.lower() == flag.lower() and i + 1 < len(parts):
                return parts[i + 1]
    for m in GGUF_RE.finditer(cmd):
        t = (m.group(1) or m.group(2) or "").strip().strip('"').rstrip(",;")
        if t.lower().endswith(".gguf"):
            return t
    return None


def json_llama_hits(obj, path=()):
    res = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            res += json_llama_hits(v, path + (str(k),))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            res += json_llama_hits(v, path + ("[%d]" % i,))
    elif isinstance(obj, str) and ("llama-server" in obj.lower() or "llama.exe" in obj.lower()):
        res.append((path, obj))
    return res


def find_brain_cmd():
    """Ищет команду мозга: сначала start_marfa.json, потом другие конфиги."""
    cands = [ROOT / "start_marfa.json"]
    best = None  # (score, файл, команда)
    for p in cands:
        if not p.exists():
            continue
        text, enc = read_smart(p)
        if text is None:
            continue
        try:
            data = json.loads(text)
        except Exception:
            continue
        for _path, val in json_llama_hits(data):
            score = 10
            if best is None:
                best = (score, p, val)
            break
        if best:
            break
    if best:
        return best[1], best[2]
    # запасной путь: ищем в текстовых конфигах строку с llama-server и -m
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames
                       if d.lower() not in {"venv", ".venv", "site-packages",
                                            "__pycache__", ".git", "logs", "backup",
                                            "models", "_trash", "node_modules"}
                       and "source code" not in d.lower()]
        for f in filenames:
            if os.path.splitext(f)[1].lower() not in TEXT_EXT:
                continue
            if f.lower().startswith("marfa_repair"):
                continue
            p = Path(dirpath) / f
            try:
                if p.stat().st_size > 2000000:
                    continue
            except OSError:
                continue
            text, enc = read_smart(p)
            if not text:
                continue
            for line in text.splitlines():
                low = line.lower()
                if ("llama-server" in low or "llama.exe" in low) and " -m " in low and ".gguf" in low:
                    return p, line.strip()
    return None, None


def patched_files_list():
    """Список текстовых конфигов дома (для точечных правок)."""
    files = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames
                       if d.lower() not in {"venv", ".venv", "site-packages",
                                            "__pycache__", ".git", "logs", "backup",
                                            "models", "_trash", "node_modules"}
                       and "source code" not in d.lower()]
        for f in filenames:
            if os.path.splitext(f)[1].lower() not in TEXT_EXT:
                continue
            if f.lower().startswith("marfa_repair"):
                continue
            p = Path(dirpath) / f
            try:
                if p.stat().st_size > 2000000:
                    continue
            except OSError:
                continue
            files.append(p)
    return files


def backup_into(p, bdir):
    dest = bdir / p.name
    n = 1
    while dest.exists():
        dest = bdir / ("%d__%s" % (n, p.name))
        n += 1
    rel = None
    try:
        rel = p.relative_to(ROOT)
    except Exception:
        pass
    if rel:
        sub = bdir / str(rel.parent)
        try:
            sub.mkdir(parents=True, exist_ok=True)
            dest = sub / p.name
            n = 1
            while dest.exists():
                dest = sub / ("%d__%s" % (n, p.name))
                n += 1
        except Exception:
            pass
    try:
        shutil.copy2(p, dest)
        return dest
    except Exception:
        return None


def patch_model_everywhere(old_base, new_base, bdir):
    """Точечно меняет имя модели в конфигах (как repair5). Возвращает число файлов."""
    changed = 0
    for p in patched_files_list():
        text, enc = read_smart(p)
        if not text or old_base.lower() not in text.lower():
            continue
        backup_into(p, bdir)
        txt2 = re.sub(re.escape(old_base), new_base, text, flags=re.I)
        if p.suffix.lower() == ".json":
            try:
                json.loads(txt2)
            except Exception:
                out("  [!!] %s: после правки JSON сломан — не трогаю." % p.name)
                continue
        try:
            write_smart(p, txt2, enc or "utf-8")
            try:
                show = str(p.relative_to(ROOT))
            except Exception:
                show = str(p)
            out("  [OK] %s: модель заменена" % show)
            changed += 1
        except Exception as ex:
            out("  [!] %s: не записан (%s)" % (p.name, ex))
    return changed


def patch_exe_token(bdir):
    """Если движок стал llama.exe serve: правит ТОЛЬКО строки-вызовы движка.
    В строках-проверках процесса (tasklist/taskkill) меняет имя образа на llama.exe.
    Возвращает (число правок вызовов, число правок проверок)."""
    cmd_fixed = 0
    chk_fixed = 0
    for p in patched_files_list():
        text, enc = read_smart(p)
        if not text or "llama-server.exe" not in text.lower():
            continue
        lines = text.splitlines()
        touched = False
        for i, line in enumerate(lines):
            if "llama-server.exe" not in line.lower():
                continue
            low = line.lower()
            if "-m " in low or "brain_cmd" in low or "--port" in low:
                lines[i] = re.sub(r"llama-server\.exe", "llama.exe serve", line,
                                  flags=re.I)
                cmd_fixed += 1
                touched = True
            elif ("tasklist" in low or "taskkill" in low or "imagename" in low
                  or "getprocess" in low):
                lines[i] = re.sub(r"llama-server\.exe", "llama.exe", line,
                                  flags=re.I)
                chk_fixed += 1
                touched = True
            else:
                lines[i] = re.sub(r"llama-server\.exe", "llama.exe serve", line,
                                  flags=re.I)
                cmd_fixed += 1
                touched = True
        if not touched:
            continue
        txt2 = "\n".join(lines)
        if not text.endswith("\n") and txt2.endswith("\n"):
            txt2 = txt2[:-1]
        if p.suffix.lower() == ".json":
            try:
                json.loads(txt2)
            except Exception:
                out("  [!!] %s: после правки JSON сломан — не трогаю." % p.name)
                continue
        backup_into(p, bdir)
        try:
            write_smart(p, txt2, enc or "utf-8")
            try:
                show = str(p.relative_to(ROOT))
            except Exception:
                show = str(p)
            out("  [OK] %s: вызов движка переписан" % show)
        except Exception as ex:
            out("  [!] %s: не записан (%s)" % (p.name, ex))
    return cmd_fixed, chk_fixed


# ---------------- версии и инвентарь бинарников ----------------

def version_of(bin_path):
    """Запускает <bin> --version, возвращает (текст, номер_сборки|None)."""
    try:
        r = subprocess.run([str(bin_path), "--version"],
                           capture_output=True, timeout=20)
    except Exception:
        return "(не запустился)", None
    txt = ((r.stdout or b"") + b"\n" + (r.stderr or b"")).decode("utf-8", "replace")
    head = " | ".join(x.strip() for x in txt.splitlines() if x.strip())[:200]
    nums = [int(x) for x in re.findall(r"\bb(\d{3,6})\b", txt)]
    nums += [int(x) for x in re.findall(r"version[: ]+(\d{3,6})", txt, flags=re.I)]
    build = max(nums) if nums else None
    return head, build


def inventory_binaries():
    """Все llama-server.exe / llama.exe в доме, кроме venv/backup/_trash."""
    found = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames
                       if d.lower() not in {"venv", ".venv", "site-packages",
                                            "__pycache__", ".git", "logs", "backup",
                                            "backups", "models", "_trash",
                                            "node_modules", "onedrivetemp"}
                       and "source code" not in d.lower()]
        for f in filenames:
            if f.lower() in ("llama-server.exe", "llama.exe"):
                found.append(Path(dirpath) / f)
                if len(found) >= 10:
                    return found
    return found


# ---------------- GitHub: свежая ночная сборка ----------------

def gh_get(url, timeout=30, binary=False, max_bytes=None):
    req = urllib.request.Request(url, headers={"User-Agent": "marfa-repair6"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if binary:
            chunks = []
            total = 0
            while True:
                c = r.read(1024 * 1024)
                if not c:
                    break
                total += len(c)
                chunks.append(c)
                if max_bytes and total >= max_bytes:
                    break
            return b"".join(chunks)
        return r.read(2000000).decode("utf-8", "replace")


def pick_asset(names, prefer):
    """Выбирает zip-ассет: bin-win-<prefer>-x64.zip, потом avx2, потом любой win."""
    def ok(n):
        nl = n.lower()
        return (nl.endswith(".zip") and "win" in nl and "x64" in nl)
    pool = [n for n in names if ok(n)]
    heavy = ("cuda", "vulkan", "sycl", "rocm", "adreno", "hip")
    if prefer in heavy:
        pref = [n for n in pool if prefer in n.lower()]
        if pref:
            return pref[0]
    light = [n for n in pool if not any(h in n.lower() for h in heavy)]
    for key in (prefer, "cpu", "avx2"):
        for n in light:
            if key in n.lower():
                return n
    if light:
        return light[0]
    return None


def resolve_download():
    """Возвращает (url_или_None, описание_пути)."""
    notes = []
    # 1) прямая ссылка от владельца
    if LLAMA_URL:
        return LLAMA_URL, "прямая ссылка MARFA_LLAMA_URL"
    # 2) опрос GitHub API: latest -> nightly-tag.txt -> ассеты сборки
    tag = LLAMA_TAG
    try:
        latest = json.loads(gh_get(GH_API_LATEST, timeout=30))
        assets = latest.get("assets") or []
        txt_url = None
        direct_zip = None
        for a in assets:
            nm = (a.get("name") or "").lower()
            if nm == "nightly-tag.txt":
                txt_url = a.get("browser_download_url")
            elif nm.endswith(".zip") and "win" in nm:
                direct_zip = a.get("browser_download_url")
        if not tag and txt_url:
            tag = gh_get(txt_url, timeout=20).strip().splitlines()[0].strip()
            notes.append("nightly-tag.txt говорит: свежая сборка %s" % tag)
        if not tag and direct_zip:
            notes.append("у релиза %s есть готовый zip" % latest.get("tag_name"))
            return direct_zip, "; ".join(notes)
    except Exception as ex:
        notes.append("GitHub API не ответил (%s) — пробую напрямую." % type(ex).__name__)
    # 3) без API: вытяну tag из nightly-tag.txt напрямую (это не API, лимитов нет)
    if not tag:
        try:
            tag = gh_get(NIGHTLY_TXT_URL, timeout=20).strip().splitlines()[0].strip()
            notes.append("напрямую из nightly-tag.txt: сборка %s" % tag)
        except Exception as ex:
            notes.append("nightly-tag.txt не прочитался (%s)." % type(ex).__name__)
    # 4) подстраховка: известные свежие сборки
    if not tag:
        tag = KNOWN_TAGS[0]
        notes.append("беру известную сборку %s (список подстраховки)." % tag)
    # ассеты сборки: попробуем через API, потом прямые имена
    try:
        rel = json.loads(gh_get("https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/%s" % tag, timeout=30))
        names = [a.get("name") for a in (rel.get("assets") or [])]
        pick = pick_asset(names, PREFER)
        if pick:
            for a in rel.get("assets") or []:
                if a.get("name") == pick:
                    notes.append("выбран ассет: %s (%s)" % (pick, hsize(a.get("size") or 0)))
                    return a.get("browser_download_url"), "; ".join(notes)
    except Exception:
        pass
    # прямые ссылки-догадки по шаблону имени
    for pat in ("llama-%s-bin-win-%s-x64.zip", "llama-%s-win-%s-x64.zip"):
        for backend in (PREFER, "cpu", "avx2"):
            url = ("https://github.com/ggml-org/llama.cpp/releases/download/"
                   "%s/" % tag) + (pat % (tag, backend))
            try:
                req = urllib.request.Request(url, method="HEAD",
                                             headers={"User-Agent": "marfa-repair6"})
                with urllib.request.urlopen(req, timeout=20):
                    notes.append("прямая ссылка сошлась: %s" % url.rsplit("/", 1)[-1])
                    return url, "; ".join(notes)
            except Exception:
                continue
    for t2 in KNOWN_TAGS:
        if t2 == tag:
            continue
        url = ("https://github.com/ggml-org/llama.cpp/releases/download/"
               "%s/llama-%s-bin-win-cpu-x64.zip" % (t2, t2))
        try:
            req = urllib.request.Request(url, method="HEAD",
                                         headers={"User-Agent": "marfa-repair6"})
            with urllib.request.urlopen(req, timeout=20):
                notes.append("подстраховка: сборка %s" % t2)
                return url, "; ".join(notes)
        except Exception:
            continue
    return None, "; ".join(notes)


def download(url, dest):
    out("  Качаю: %s" % url)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "marfa-repair6"})
        with urllib.request.urlopen(req, timeout=60) as r:
            total_hdr = r.headers.get("Content-Length")
            total = int(total_hdr) if total_hdr else 0
            t0 = time.monotonic()
            done = 0
            last = 0.0
            with open(dest, "wb") as f:
                while True:
                    c = r.read(1024 * 1024)
                    if not c:
                        break
                    f.write(c)
                    done += len(c)
                    now = time.monotonic()
                    if now - last >= 5:
                        if total:
                            out("  ... %s из %s (%.0f с)" % (hsize(done), hsize(total), now - t0))
                        else:
                            out("  ... %s (%.0f с)" % (hsize(done), now - t0))
                        last = now
                    if DL_TIMEOUT and (now - t0) > DL_TIMEOUT:
                        out("  [!] Таймаут скачивания %d с." % DL_TIMEOUT)
                        return False
        out("  [OK] скачано: %s" % hsize(done))
        return done > 100000
    except Exception as ex:
        out("  [!] Скачивание не удалось: %s" % ex)
        return False


def extract_server(zippath, destdir):
    """Распаковывает и находит сервер: (путь_к_серверу|None, папка_бинарников|None,
    имя_сервера)."""
    try:
        with zipfile.ZipFile(zippath) as z:
            z.extractall(destdir)
    except Exception as ex:
        out("  [!] Распаковка не удалась: %s" % ex)
        return None, None, None
    servers = []
    for dirpath, dirnames, filenames in os.walk(destdir):
        for f in filenames:
            if f.lower() == "llama-server.exe":
                servers.append((Path(dirpath) / f, "llama-server.exe"))
    if not servers:
        for dirpath, dirnames, filenames in os.walk(destdir):
            for f in filenames:
                if f.lower() == "llama.exe":
                    servers.append((Path(dirpath) / f, "llama.exe"))
    if not servers:
        out("  [!!] В архиве нет ни llama-server.exe, ни llama.exe!")
        names = []
        for dirpath, dirnames, filenames in os.walk(destdir):
            names += filenames[:20]
        out("  (в архиве: %s...)" % ", ".join(sorted(set(names))[:20]))
        return None, None, None
    srv, name = servers[0]
    return srv, srv.parent, name


def swap_binaries(bin_dir, bdir):
    """Бэкапит совпадающие по именам файлы в llama.cpp\\ и копирует новые поверх."""
    target = ROOT / "llama.cpp"
    oldbin = bdir / "oldbin"
    try:
        oldbin.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    copied = 0
    backed = 0
    for src in sorted(bin_dir.iterdir()):
        if not src.is_file():
            continue
        dst = target / src.name
        if dst.exists():
            try:
                shutil.copy2(dst, oldbin / src.name)
                backed += 1
            except Exception:
                pass
        try:
            shutil.copy2(src, dst)
            copied += 1
        except Exception as ex:
            out("  [!] не скопирован %s: %s" % (src.name, ex))
    out("  [OK] новых файлов: %d, старых забэкаплено: %d (в %s)" % (copied, backed, oldbin))
    return copied


# ---------------- процессы, старт, ожидание ----------------

IMAGES = ["llama-server.exe", "llama.exe"]


def llama_running():
    try:
        r = subprocess.run(["tasklist"], capture_output=True, timeout=10)
        low = r.stdout.decode("utf-8", "replace").lower()
        for img in IMAGES:
            if img.lower() in low:
                return img
        return False
    except Exception:
        return None


def kill_llama():
    for img in IMAGES:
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
        return None, ("составная команда (%s ...): движок обновлён, стартуйте дом "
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


def start_log_path():
    return (LOGDIR / ("llama_start_%s.log" % TS)) if LOGDIR else None


def tail_log(n=25):
    logp = start_log_path()
    if not logp or not logp.exists():
        return []
    try:
        return logp.read_bytes().decode("utf-8", "replace").splitlines()[-n:]
    except Exception:
        return []


def classify_dead():
    """Читает хвост лога llama-server и ставит диагноз."""
    lines = tail_log(60)
    if not lines:
        out("  (лог запуска пуст или не создан)")
        return "unk"
    out("  Последние строки лога llama-server:")
    for line in lines[-20:]:
        out("    " + line[:160])
    txt = "\n".join(lines).lower()
    if "unknown pre-tokenizer" in txt:
        return "fmt"
    if ("invalid argument" in txt or "unrecognized" in txt
            or "unknown argument" in txt or "unknown option" in txt):
        return "flag"
    if ("out of memory" in txt or "not enough memory" in txt
            or "failed to allocate" in txt or "0xc0000017" in txt):
        return "mem"
    if "failed to open" in txt or "no such file" in txt:
        return "path"
    if "0xc0000135" in txt or ".dll" in txt:
        return "dll"
    return "unk"


DIAG = {
    "fmt": "сборка ВСЁ ЕЩЁ не знает словарь модели — посмотрим лог вместе",
    "flag": "новая сборка не приняла какой-то флаг команды — посмотрим лог вместе",
    "mem": "не хватило памяти — попробуем запасную модель или меньше слоёв",
    "path": "не найден файл (модели или библиотеки) — проверим пути",
    "dll": "не хватает DLL (обычно ставится «Распространяемый пакет VC++»)",
    "unk": "нераспознанная ошибка — посмотрим хвост лога вместе",
}


def model_id_of(pt):
    st, body = probe("http://127.0.0.1:%d/v1/models" % pt, timeout=5)
    if st == 200:
        try:
            j = json.loads(body)
            d = j.get("data") or [{}]
            return str(d[0].get("id", ""))
        except Exception:
            pass
    return ""


def restart_brain(brain_cmd, facts, wait=None):
    """Перезапуск по схеме repair5. Возвращает (state, порт, обновлённая_команда)."""
    wait = wait or BRAIN_WAIT
    ports = extract_ports(brain_cmd)
    up = brain_up(ports)
    if up and up[0]:
        out("Мозг уже отвечает на порту %s — не трогаю." % up[0])
        return "up", up[0], brain_cmd
    mtok = model_token_from_cmd(brain_cmd)
    if mtok and not token_path(mtok).exists():
        out("Файл модели «%s» не найден — старт не имеет смысла." % mtok)
        return "nomodel", None, brain_cmd
    r = llama_running()
    if r:
        out("Сейчас запущен %s (будет снят, чтобы стартовать начисто)." % r)
    kill_llama()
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
        if rr:
            saw = True
        elif rr is False and saw is not True and (time.monotonic() - t0a) > 20:
            out("  Никто не запускает движок — стартую сам.")
            break
    if state == "up":
        out("[OK] Мозг поднялся сам (порт %s)." % pt)
        facts.append("Мозг поднялся сам: порт %s." % pt)
        return "up", pt, brain_cmd
    proc, msg = start_brain(brain_cmd)
    out(msg)
    if proc is None:
        facts.append("Ручной старт не удался: %s" % msg)
        return "nostart", None, brain_cmd
    out("Жду загрузки модели (до %d с)..." % wait)
    state, pt, body = wait_health(ports, wait, proc=proc, note="загрузки модели")
    return state, pt, brain_cmd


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
    bdir = ROOT / "backup" / ("repair6_" + TS)
    out("marfa_repair6 — «пересадка черепа»: обновление движка llama.cpp")
    out("Время: %s | система: %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), sys.platform))
    out("Дом: %s" % ROOT)
    out("Ручки: DRY_RUN=%d | AUTO_WAIT=%d | BRAIN_WAIT=%d | PREFER=%s | "
        "FALLBACK_MODEL=%s | PANEL=%s"
        % (1 if DRY_RUN else 0, AUTO_WAIT, BRAIN_WAIT, PREFER,
           FALLBACK_MODEL or "-", PANEL_URL))
    if LOGPATH:
        out("Лог: %s" % LOGPATH)
    if not IS_WIN:
        out("(это не Windows: шаги с taskkill/tasklist будут мягко пропущены)")

    # ---------- Шаг 1: команда мозга и текущий движок ----------
    hdr("Шаг 1. Команда мозга и текущий движок")
    brain_src, brain_cmd = find_brain_cmd()
    brain_cmd = brain_cmd or ""
    if not brain_src:
        out("[!!] Команду мозга не нашёл (start_marfa.json пуст/изменён?) — пришлите его мне.")
        facts.append("Команда мозга не найдена.")
    else:
        out("Источник: %s" % brain_src)
        out("Команда: %s" % brain_cmd)
    ports = extract_ports(brain_cmd) if brain_cmd else [8080, 8082]
    mtok = model_token_from_cmd(brain_cmd) if brain_cmd else None
    if mtok:
        mp = token_path(mtok)
        if mp.exists():
            out("Модель: %s — ЕСТЬ (%s)" % (mtok, hsize(mp.stat().st_size)))
        else:
            out("Модель: %s — ФАЙЛА НЕТ" % mtok)
            facts.append("Файла модели «%s» нет — сначала верните модель." % mtok)

    cur_bin = ROOT / "llama.cpp" / "llama-server.exe"
    if not cur_bin.exists():
        cur_bin = ROOT / "llama.cpp" / "llama.exe"
    if cur_bin.exists():
        head, build = version_of(cur_bin)
        out("Текущий движок: %s" % cur_bin)
        out("  версия: %s (сборка: %s)" % (head, build if build else "?"))
        facts.append("Старый движок: %s (сборка %s)." % (cur_bin.name, build if build else "?"))
    else:
        out("[!] Движка в llama.cpp\\ не вижу — буду ставить с нуля.")

    minor("Другие движки в доме")
    others = inventory_binaries()
    newer_local = None
    for b in others:
        if cur_bin.exists() and b.resolve() == cur_bin.resolve():
            continue
        head, build = version_of(b)
        out("  %s — сборка %s" % (b, build if build else "?"))
        if build and (cur_bin is None or not cur_bin.exists()):
            newer_local = b
        elif build:
            _h, cur_b = version_of(cur_bin)
            if cur_b is None or build > cur_b:
                if newer_local is None:
                    newer_local = b
    if newer_local:
        out("  -> есть движок поновее в доме: %s (обойдёмся без скачивания)" % newer_local)
        facts.append("Нашёлся локальный движок новее: %s." % newer_local)

    # ---------- Шаг 2: свежая сборка ----------
    hdr("Шаг 2. Свежая сборка llama.cpp (GitHub)")
    zip_url, note = (None, "")
    use_local = None
    if newer_local is not None and not LLAMA_URL:
        use_local = newer_local
        out("Беру локальный движок: %s" % use_local)
    else:
        zip_url, note = resolve_download()
        if note:
            out("Путь: %s" % note)
        if zip_url:
            out("Ссылка: %s" % zip_url)
        else:
            out("[!!] Ссылку на свежую сборку не добыть (сеть? лимиты GitHub?).")
            if not FALLBACK_MODEL:
                out("    Подсказка: MARFA_FALLBACK_MODEL=Qwen3-8B-Q4_K_M.gguf — "
                    "включит запасной мозг без обновления движка.")

    # ---------- Шаг 3: скачивание и подмена ----------
    hdr("Шаг 3. Скачивание и подмена движка")
    new_server = None
    server_name = None
    if DRY_RUN:
        out("DRY_RUN=1: показал план, ничего не качаю и не меняю.")
    elif use_local is not None:
        new_server = use_local
        server_name = use_local.name
        out("Локальная замена: %s" % use_local)
    elif zip_url:
        try:
            bdir.mkdir(parents=True, exist_ok=True)
        except Exception as ex:
            out("[!] Не создать %s: %s" % (bdir, ex))
        zippath = bdir / "llama_new.zip"
        if download(zip_url, zippath):
            newdir = bdir / "newbin"
            new_server, bin_dir, server_name = extract_server(zippath, newdir)
            if bin_dir is not None:
                n = swap_binaries(bin_dir, bdir)
                facts.append("Движок подменён: файлов %d (backup: %s)." % (n, bdir / "oldbin"))
        else:
            out("[!!] Скачать не вышло — сеть, наверное, недоступна.")
    else:
        out("Пропуск: ссылки нет.")

    exe_scheme_old = True   # True = llama-server.exe, False = llama.exe serve
    if new_server is not None and not DRY_RUN:
        exe_scheme_old = (server_name or "").lower() == "llama-server.exe"
        if not exe_scheme_old:
            out("В новой сборке привычного llama-server.exe нет — используется llama.exe serve.")
            out("Правлю вызовы движка в конфигах (с бэкапом):")
            try:
                bdir.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass
            nc, nk = patch_exe_token(bdir)
            out("  вызовов поправлено: %d, проверок процесса: %d" % (nc, nk))
            facts.append("Движок стал «llama.exe serve»: правок вызовов %d, проверок %d."
                         % (nc, nk))
            brain_src, brain_cmd = find_brain_cmd()
            brain_cmd = brain_cmd or ""
            if brain_cmd:
                out("Команда мозга после правки: %s" % brain_cmd)
        # проверка, что новый движок вообще запускается
        head, build = version_of(ROOT / "llama.cpp" / (server_name or "llama-server.exe"))
        out("Новый движок: %s (сборка %s)" % (head, build if build else "?"))
        facts.append("Новый движок в деле: сборка %s." % (build if build else "?"))
        if "не запустился" in head:
            out("[!!] Новый движок не запускается — откат и дальше по запасному пути.")
            oldbin = bdir / "oldbin"
            if oldbin.exists():
                for f in oldbin.iterdir():
                    try:
                        shutil.copy2(f, ROOT / "llama.cpp" / f.name)
                    except Exception:
                        pass
                out("  (старые файлы возвращены из backup)")

    # ---------- Шаг 4: перезапуск мозга ----------
    hdr("Шаг 4. Перезапуск мозга")
    state, pt = None, None
    if DRY_RUN:
        out("Пропуск (DRY_RUN=1).")
    elif not brain_cmd:
        out("Пропуск: команды мозга нет.")
        state = "nocmd"
    else:
        state, pt, brain_cmd = restart_brain(brain_cmd, facts)
        if state == "up":
            mid = model_id_of(pt)
            out("[OK] МОЗГ ЖИВ: порт %s, модель: %s" % (pt, mid or "?"))
            facts.append("Мозг жив: порт %s, модель %s." % (pt, mid or "?"))
        elif state == "timeout_alive":
            out("[!] Процесс жив, но за %d с не ответил — 40 ГБ грузятся небыстро. "
                "подождите и гляньте %s" % (BRAIN_WAIT, start_log_path()))
            facts.append("Мозг грузится дольше %d с — ждём." % BRAIN_WAIT)
        elif state == "dead":
            diag = classify_dead()
            out("[!!] Мозг не поднялся. Диагноз: %s — %s." % (diag, DIAG.get(diag, "?")))
            facts.append("Мозг не поднялся после обновления: %s." % diag)
        else:
            if state != "up":
                out("[!] Старт не состоялся (%s)." % state)

    # ---------- Шаг 5: запасной мозг (если всё плохо) ----------
    need_fallback = (not DRY_RUN) and FALLBACK_MODEL and state in (
        None, "dead", "nostart", "nomodel", "nocmd")
    if state == "timeout_alive":
        need_fallback = False
    if DRY_RUN and FALLBACK_MODEL:
        out("(осмотр: запасной мозг назначен, но в DRY_RUN не поднимаю)")
    elif need_fallback:
        hdr("Шаг 5. Запасной мозг: %s" % FALLBACK_MODEL)
        fb = ROOT / "models" / FALLBACK_MODEL
        if not fb.exists():
            out("[!!] файла %s нет в models\\ — пропуск." % FALLBACK_MODEL)
        elif mtok and base_name(mtok).lower() == FALLBACK_MODEL.lower():
            out("Мы уже на запасной модели — второго захода не будет.")
        else:
            out("Меняю модель в конфигах (с бэкапом):")
            try:
                bdir.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass
            old_base = base_name(mtok) if mtok else ""
            n = patch_model_everywhere(old_base, FALLBACK_MODEL, bdir) if old_base else 0
            out("Файлов поправлено: %d" % n)
            brain_src, brain_cmd = find_brain_cmd()
            brain_cmd = brain_cmd or ""
            if brain_cmd:
                out("Команда мозга: %s" % brain_cmd)
                state2, pt2, _ = restart_brain(brain_cmd, facts, wait=BRAIN_WAIT)
                if state2 == "up":
                    mid = model_id_of(pt2)
                    out("[OK] ЗАПАСНОЙ МОЗГ ЖИВ: порт %s, модель: %s" % (pt2, mid or "?"))
                    facts.append("Запасной мозг жив: порт %s, модель %s." % (pt2, mid or "?"))
                elif state2 == "timeout_alive":
                    out("[!] грузится дольше %d с — посмотрите лог." % BRAIN_WAIT)
                    facts.append("Запасной мозг грузится — ждём.")
                else:
                    d2 = classify_dead() if state2 == "dead" else "unk"
                    out("[!!] Запасной мозг тоже не поднялся: %s — %s"
                        % (d2, DIAG.get(d2, "?")))
                    facts.append("Запасной мозг не поднялся: %s." % d2)
    elif FALLBACK_MODEL and not need_fallback and not DRY_RUN:
        out("")
        out("(запасной мозг не понадобился)")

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
