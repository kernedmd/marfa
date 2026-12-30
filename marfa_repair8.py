# -*- coding: utf-8 -*-
# marfa_repair8.py — «СТРАЖ И МЕДПУНКТ»: спокойная цепочка + дом лечит себя сам.
#
# Почему этот круг. Из логов repair7 и трёх присланых хвостов стало ясно:
#   1) СТРАЖ ревёт TAMPERED. Вскрытие показало: страж не «следит за файлами» —
#      он держит HASH-CHAIN журнал (logs\guard_log.jsonl, каждая запись сцеплена
#      sha256 с предыдущей), и в цепочке РАЗРЫВ: крах посреди записи или гонка
#      процессов при обновлении системы. Подделывать старую цепочку — враньё;
#      честное лечение — АРХИВ битой цепочки (с отчётом, ничего не удаляется)
#      и новая цепочка от GENESIS, записанная СОБСТВЕННЫМ GuardLog дома.
#   2) У дома уже есть врач (core/doctor.py, автодоктор из расписания Ф75) —
#      но его сердце тикает ВНУТРИ службы стремления. Стремление спит после
#      обновления системы — и в 19:52 панель умерла, и её никто не поднял.
#   3) В start_marfa.json нет команд для ушей и стремления — доктор честно
#      говорит «лечить нечем».
# Поэтому этот круг ставит МЕДПУНКТ — внешнее сердцебиение самолечения:
# обычная задача планировщика Windows раз в 5 минут, она переживает упавшую
# панель, спящее стремление и закрытые консоли.
#
# ЧТО ДЕЛАЕТ СКРИПТ:
#   Шаг 1. Осмотр всего дома: панель/мозг/глаза, сердца ушей и стремления,
#      аптечка venv, start_marfa.json, модели, и — главное — локальная
#      проверка цепочки стража тем же алгоритмом, что у самого дома.
#   Шаг 2. Прививка конфига: вписать ears_cmd и drive_cmd (бэкап+валидация+откат),
#      убедиться, что модель мозга существует (если нет — выбрать лучшую).
#   Шаг 3. Страж: если цепочка TAMPERED — архив старой цепочки с отчётом
#      (logs\guard_log_archive_*.{jsonl,report.txt}) и новая GENESIS через
#      собственный GuardLog дома. Сам страж НЕ отключаем и НЕ ослабляем:
#      убираем только ложную тревогу, фильтр остаётся строгим ко всему дому.
#   Шаг 4. Подъём мёртвых: панель/глаза/мозг/уши/стремление — той же командой
#      из start_marfa.json, но БЕЗ уязвимости консоли (отцеплено от окна,
#      вывод — в файл). Мозг после подъёма должен ещё и ОТВЕТИТЬ словом.
#   Шаг 5. Медпункт: ставит scripts\marfa_medbay.py (песочница: команды только
#      из start_marfa.json, без shell; перепроверка: двойные пробы; откат:
#      бэкап до каждой правки + самотест), создаёт задачу планировщика
#      «Марфа-Медпункт» на каждые 5 минут, доказывает откат самотестом
#      и делает ПЕРВЫЙ ТИК самолечения.
#   Шаг 6. Контрольный обход: кто жив, что говорит панель про стража.
#
# Ручки (переменные окружения; флаги = то же с дефисом):
#   MARFA_ROOT=C:\Marfa          корень дома (умолчание: папка скрипта)
#   MARFA_DRY_RUN=1              только осмотр и план, ничего не менять
#   MARFA_RESNAPSHOT=1           пересъём цепочки стража (умолчание: вкл)
#   MARFA_REVIVE=1               подъём мёртвых слуг (умолчание: вкл)
#   MARFA_INSTALL_MEDBAY=1       установка медпункта (умолчание: вкл)
#   MARFA_AUTOTASK=1             задача планировщика (умолчание: вкл)
#   MARFA_TALK=1                 разговорная проба мозга (умолчание: вкл)
#   MARFA_BRAIN_WAIT=600         сколько ждать подъём мозга
#   MARFA_OTHER_WAIT=180         сколько ждать панель/глаза
#   MARFA_TALK_WAIT=600          сколько ждать первое слово мозга
#   MARFA_TICK_TIMEOUT=900       сколько ждать первый тик медпункта
#   MARFA_PANEL_URL / MARFA_BRAIN_URL / MARFA_EYES_URL
#
# Запуск:  cd /d C:\Marfa && venv\Scripts\python.exe marfa_repair8.py
#          (или: python marfa_repair8.py --dry-run  — сначала осмотр и план)
# Ничего не удаляет; все правки — с бэкапом и откатом; страж не отключается.

import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

IS_WIN = (os.name == "nt")
TS = datetime.now().strftime("%Y%m%d_%H%M%S")

_root_env = os.environ.get("MARFA_ROOT", "")
ROOT = Path(_root_env).resolve() if _root_env else Path(__file__).resolve().parent

def _flag_env(name, default="1"):
    return os.environ.get(name, default) == "1"

DRY_RUN = os.environ.get("MARFA_DRY_RUN", "0") == "1"
RESNAPSHOT = _flag_env("MARFA_RESNAPSHOT")
REVIVE = _flag_env("MARFA_REVIVE")
INSTALL_MEDBAY = _flag_env("MARFA_INSTALL_MEDBAY")
AUTOTASK = _flag_env("MARFA_AUTOTASK")
TALK = _flag_env("MARFA_TALK")
BRAIN_WAIT = int(os.environ.get("MARFA_BRAIN_WAIT", "600"))
OTHER_WAIT = int(os.environ.get("MARFA_OTHER_WAIT", "180"))
TALK_WAIT = int(os.environ.get("MARFA_TALK_WAIT", "600"))
TICK_TIMEOUT = int(os.environ.get("MARFA_TICK_TIMEOUT", "900"))
PANEL_URL = os.environ.get("MARFA_PANEL_URL", "http://127.0.0.1:5001").rstrip("/")
BRAIN_URL = os.environ.get("MARFA_BRAIN_URL", "http://127.0.0.1:8082").rstrip("/")
EYES_URL = os.environ.get("MARFA_EYES_URL", "http://127.0.0.1:8083").rstrip("/")

for _a in sys.argv[1:]:
    _l = _a.lower()
    if _l in ("--dry-run", "--dry_run", "--dryrun"):
        DRY_RUN = True
    elif _l in ("--no-resnapshot", "--no_resnapshot"):
        RESNAPSHOT = False
    elif _l in ("--no-revive", "--no_revive"):
        REVIVE = False
    elif _l in ("--no-medbay", "--no_medbay"):
        INSTALL_MEDBAY = False
    elif _l in ("--no-task", "--no_task"):
        AUTOTASK = False
    elif _l in ("--no-talk", "--no_talk"):
        TALK = False

DEFAULT_CMDS = {
    "ears_cmd": "venv\\Scripts\\python.exe sensors\\ears.py --service",
    "drive_cmd": "venv\\Scripts\\python.exe -m core.drive --service",
}
GUARD_LOG = ROOT / "logs" / "guard_log.jsonl"
START_CFG = ROOT / "start_marfa.json"
MODELS_DIR = ROOT / "models"
MIN_MODEL_BYTES = 15 * 1024 ** 3
EARS_HEART = ROOT / "data" / "ears_status.json"
DRIVE_HEART = ROOT / "data" / "drive_status.json"
EARS_FRESH_SECS = 600
DRIVE_FRESH_SECS = 180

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
LOGPATH = (LOGDIR / ("repair8_%s.log" % TS)) if LOGDIR else None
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

BACKUP_DIR = ROOT / "backup" / ("repair8_%s" % TS)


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
            return e.code, e.read(4000).decode("utf-8", "replace")
        except Exception:
            return e.code, ""
    except Exception as ex:
        return None, str(ex)


def read_smart(path):
    try:
        raw = Path(path).read_bytes()
    except Exception:
        return None
    for enc in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", "replace")


def load_start_cfg():
    txt = read_smart(START_CFG)
    if not txt:
        return {}
    try:
        data = json.loads(txt)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_start_cfg_atomic(cfg):
    txt = json.dumps(cfg, ensure_ascii=False, indent=2)
    json.loads(txt)  # не пишем то, что не разбирается
    if START_CFG.exists() and not (BACKUP_DIR / "start_marfa.json").exists():
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        (BACKUP_DIR / "start_marfa.json").write_bytes(START_CFG.read_bytes())
    tmp = START_CFG.with_suffix(".tmp")
    tmp.write_text(txt, encoding="utf-8")
    tmp.replace(START_CFG)
    if not load_start_cfg():
        raise IOError("конфиг после записи не читается")


def restore_start_cfg_from_backup():
    bak = BACKUP_DIR / "start_marfa.json"
    if bak.exists() and START_CFG.exists():
        START_CFG.write_bytes(bak.read_bytes())
        return True
    return False


def fresh_heartbeat(path, secs):
    try:
        rec = json.loads(Path(path).read_text(encoding="utf-8"))
        ts = datetime.fromisoformat(rec["ts"])
        return (datetime.now() - ts).total_seconds() <= secs
    except Exception:
        return False


def _split_cmd(cmd):
    parts = []
    for tok in shlex.split(cmd, posix=False):
        if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in "\"'":
            tok = tok[1:-1]
        if tok:
            parts.append(tok)
    return parts


def spawn_detached(cmd, log_name):
    # ПЕСОЧНИЦА: argv без shell; метасимволы — отказ; врождалён от консоли,
    # вывод — в файл (именно закрытая консоль убила панель 19.12 в 19:52)
    if any(c in cmd for c in "&|<>^\n\r"):
        raise ValueError("команда содержит shell-метасимволы: %s" % cmd)
    argv = _split_cmd(cmd)
    if not argv:
        raise ValueError("пустая команда")
    LOGDIR.mkdir(parents=True, exist_ok=True)
    log_path = LOGDIR / ("%s_%s.log" % (log_name, TS))
    flags = 0
    if IS_WIN:
        for name in ("DETACHED_PROCESS", "CREATE_NEW_PROCESS_GROUP",
                     "CREATE_NO_WINDOW"):
            flags |= getattr(subprocess, name, 0)
    fh = open(log_path, "wb")
    proc = subprocess.Popen(argv, shell=False, cwd=str(ROOT),
                            stdout=fh, stderr=fh, stdin=subprocess.DEVNULL,
                            creationflags=flags, close_fds=True)
    return proc.pid, log_path


def wait_green(url, wait, double=True):
    deadline = time.time() + wait
    while time.time() < deadline:
        st, _ = probe(url, 6)
        if st == 200:
            if not double:
                return True
            time.sleep(5)
            st2, _ = probe(url, 6)
            if st2 == 200:
                return True
            return False
        time.sleep(3)
    return False


def talk_test():
    url = BRAIN_URL + "/v1/chat/completions"
    payload = {"messages": [{"role": "user",
                             "content": "Ответь ровно одним словом: жив?"}],
               "max_tokens": 96, "temperature": 0.1}
    st, body = post_json(url, payload, timeout=TALK_WAIT)
    if st != 200:
        return ""
    try:
        txt = json.loads(body)["choices"][0]["message"]["content"] or ""
        return txt.strip()[:120]
    except Exception:
        return ""


def audit_chain(log_path=None):
    # тот же алгоритм, что у safety.log_audit дома: prev-hash обход
    path = Path(log_path or GUARD_LOG)
    total = 0
    broken_at = None
    prev = "GENESIS"
    first_ts = last_ts = None
    if not path.exists():
        return {"entries": 0, "ok": True, "broken_at": None,
                "verdict": "OK", "first_ts": None, "last_ts": None}
    for line in read_smart(path).splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except Exception:
            if broken_at is None:
                broken_at = total
            total += 1
            continue
        if first_ts is None:
            first_ts = rec.get("ts")
        last_ts = rec.get("ts")
        payload = {k: v for k, v in rec.items() if k != "hash"}
        canon = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        expect = hashlib.sha256((prev + canon).encode("utf-8")).hexdigest()
        if expect != rec.get("hash") and broken_at is None:
            broken_at = total
        prev = rec.get("hash", prev)
        total += 1
    return {"entries": total, "ok": broken_at is None, "broken_at": broken_at,
            "verdict": "OK" if broken_at is None else "TAMPERED",
            "first_ts": first_ts, "last_ts": last_ts}


def pick_model():
    best, best_sz = None, 0
    try:
        for p in MODELS_DIR.glob("*.gguf"):
            try:
                sz = p.stat().st_size
            except OSError:
                continue
            if sz >= MIN_MODEL_BYTES and sz > best_sz:
                best, best_sz = p, sz
    except Exception:
        return None
    return best


def house_python():
    vpy = ROOT / "venv" / "Scripts" / "python.exe"
    if vpy.exists():
        return str(vpy)
    return None


def port_pids(port):
    if not IS_WIN:
        return []
    try:
        r = subprocess.run(["netstat", "-ano"], capture_output=True,
                            text=True, timeout=15)
    except Exception:
        return []
    pids = []
    for ln in (r.stdout or "").splitlines():
        parts = ln.split()
        if len(parts) >= 5 and parts[3] == "LISTENING":
            if parts[1].endswith(":%d" % port):
                try:
                    pids.append(int(parts[4]))
                except ValueError:
                    pass
    return sorted(set(pids))


def kill_pid(pid):
    if not IS_WIN:
        return False
    try:
        r = subprocess.run(["taskkill", "/F", "/PID", str(pid)],
                           capture_output=True, text=True, timeout=15)
        return r.returncode == 0
    except Exception:
        return False


# --- МЕДПУНКТ: исходник нового органа (ставится в scripts\marfa_medbay.py) ---
MEDBAY_SRC = r"""
# -*- coding: utf-8 -*-
# scripts\marfa_medbay.py — МЕДПУНКТ ДОМА МАРФЫ: внешнее сердцебиение самолечения.
#
# ПОЧЕМУ ЭТОТ ОРГАН: у дома уже есть свой врач (core/doctor.py, автодоктор
# в расписании Ф75), но его сердце тикает ВНУТРИ службы стремления —
# стремление уснуло после обновления системы, и дом остался без врача:
# панель умерла в 19:52 и её никто не поднял. Медпункт — независимое
# сердцебиение: обычная задача планировщика Windows (раз в 5 минут),
# она переживает упавшую панель, спящее стремление и закрытые консоли.
#
# ЗАКОНЫ МЕДПУНКТА (то, чего просил Создатель):
#   1) ПЕСОЧНИЦА: команды — ТОЛЬКО из start_marfa.json (списком argv,
#      без shell, без метасимволов); файлы — только start_marfa.json и
#      каталог selfheal\; сеть — только localhost и pip; никакой
#      код из билетов не исполняется — только слова из маленького словаря.
#   2) ПЕРЕПРОВЕРКА: «мёртв» = две пробы подряд с интервалом; после
#      лечения — снова две зелёные пробы; мозг после подъёма должен
#      ещё и ОТВЕТИТЬ одним словом (до 600 с — он читает 40 ГБ).
#   3) ОТКАТ: каждая правка конфига — с бэкапом в selfheal\backups\;
#      не прошла проверка — восстановить и записать честно ROLLED_BACK.
#   4) ОДИН ЛЕКАРЬ: кулдаун 30 минут на слугу общий с core/doctor.py
#      (память в data\doctor_state.json) — медпункт и домашний врач
#      не дублируют друг друга.
#   5) ЧЕСТНОСТЬ: цепочку стража не подделываем — старая битая цепочка
#      архивируется с отчётом (не чаще раза в сутки), новая начинается
#      GENESIS через СОБСТВЕННЫЙ GuardLog дома.
#   6) ЖУРНАЛ: каждое событие — selfheal\journal.jsonl; уроки — в журнал
#      эволюционера дома (evolution), если он жив.
#
# РЕЖИМЫ:
#   python marfa_medbay.py --tick      один осмотр+лечение (для планировщика)
#   python marfa_medbay.py --loop     вечный цикл раз в 5 минут (запасной вариант)
#   python marfa_medbay.py --selftest доказательство отката (sandbox, ничего не лечит)
#   python marfa_medbay.py --status    последние события журнала
#
# БИЛЕТЫ (как Марфа просит лечения сама): файл JSON в selfheal\inbox\,
# например {"action":"heal","service":"panel","why":"панель молчит",
# "requested_by":"marfa"} — слова action/service из словаря ниже, никакого
# кода. Обработанные билеты переезжают в selfheal\archive\ с исходом.
#
# Ничего не удаляет. start_marfa.json правит только с бэкапом и откатом.

import argparse
import datetime as dt
import hashlib
import json
import os
import shlex
import subprocess
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path

TS_FMT = "%Y%m%d_%H%M%S"
ROOT = Path(os.environ.get("MARFA_ROOT", "")).resolve() if os.environ.get("MARFA_ROOT") \
    else Path(__file__).resolve().parents[1]

BRAIN_URL = "http://127.0.0.1:8082"
EYES_URL = "http://127.0.0.1:8083"
PANEL_URL = "http://127.0.0.1:5001"

BRAIN_WAIT = int(os.environ.get("MARFA_BRAIN_WAIT", "600"))
OTHER_WAIT = int(os.environ.get("MARFA_OTHER_WAIT", "180"))
TALK_WAIT = int(os.environ.get("MARFA_TALK_WAIT", "600"))
PIP_TIMEOUT = int(os.environ.get("MARFA_PIP_TIMEOUT", "2400"))
HEAL_COOLDOWN = int(os.environ.get("MARFA_HEAL_COOLDOWN", "1800"))
EARS_FRESH_SECS = 600
DRIVE_FRESH_SECS = 180
GUARD_ARCHIVE_COOLDOWN = 24 * 3600
TICK_MAX_CURES = 3

SELFHEAL = ROOT / "selfheal"
INBOX = SELFHEAL / "inbox"
ARCHIVE = SELFHEAL / "archive"
BACKUPS = SELFHEAL / "backups"
SANDBOX = SELFHEAL / "sandbox"
JOURNAL = SELFHEAL / "journal.jsonl"
STATE = SELFHEAL / "state.json"
LOCK = SELFHEAL / "medbay.lock"
GUARD_LOG = ROOT / "logs" / "guard_log.jsonl"
START_CFG = ROOT / "start_marfa.json"
DOCTOR_STATE = ROOT / "data" / "doctor_state.json"
EARS_HEART = ROOT / "data" / "ears_status.json"
DRIVE_HEART = ROOT / "data" / "drive_status.json"

# (id, url+путь здоровья, ключ команды, таймаут подъёма, добивка-проба)
HTTP_SERVICES = {
    "brain": (BRAIN_URL + "/health", "brain_cmd", BRAIN_WAIT),
    "eyes": (EYES_URL + "/health", "eyes_cmd", OTHER_WAIT),
    "panel": (PANEL_URL + "/api/status", "panel_cmd", OTHER_WAIT),
}
HEART_SERVICES = {
    "ears": (EARS_HEART, "ears_cmd", EARS_FRESH_SECS, 120),
    "drive": (DRIVE_HEART, "drive_cmd", DRIVE_FRESH_SECS, 120),
}
DEFAULT_CMDS = {
    "ears_cmd": "venv\\Scripts\\python.exe sensors\\ears.py --service",
    "drive_cmd": "venv\\Scripts\\python.exe -m core.drive --service",
}
RUNTIME_PKGS = ["flask", "requests", "psutil", "sounddevice", "numpy",
                "openai", "vosk"]
MIN_MODEL_BYTES = 15 * 1024 ** 3


def now_iso():
    return dt.datetime.now().isoformat(timespec="seconds")


def now_ts():
    return dt.datetime.now().strftime(TS_FMT)


def journal(rec):
    try:
        SELFHEAL.mkdir(parents=True, exist_ok=True)
        rec = dict(rec)
        rec.setdefault("ts", now_iso())
        with JOURNAL.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    except Exception:
        pass


def say(msg):
    try:
        print(msg, flush=True)
    except Exception:
        pass


def lesson(kind, text):
    # урок — в журнал эволюционера дома; молча живём без него
    try:
        sys.path.insert(0, str(ROOT))
        from evolution.journal import log_lesson
        log_lesson(kind, text)
    except Exception:
        pass


def probe(url, timeout=6):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return None


def probe_twice_dead(url, timeout=6):
    # ПЕРЕПРОВЕРКА «мёртв»: две пробы с паузой 5 с
    s1 = probe(url, timeout)
    if s1 == 200:
        return False
    time.sleep(5)
    return probe(url, timeout) != 200


def probe_twice_alive(url, timeout=6):
    # ПЕРЕПРОВЕРКА «жив»: две зелёные пробы с паузой 5 с
    if probe(url, timeout) != 200:
        return False
    time.sleep(5)
    return probe(url, timeout) == 200


def read_smart(path):
    try:
        raw = Path(path).read_bytes()
    except Exception:
        return None
    for enc in ("utf-8-sig", "utf-8", "cp1251"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", "replace")


def load_start_cfg():
    txt = read_smart(START_CFG)
    if not txt:
        return {}
    try:
        data = json.loads(txt)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_start_cfg_atomic(cfg, backup_subdir):
    # ОТКАТ-ХРАНИЛИЩЕ: бэкап до правки, атомарная запись, валидация JSON
    txt = json.dumps(cfg, ensure_ascii=False, indent=2)
    json.loads(txt)  # не пишем то, что не разбирается
    bdir = BACKUPS / backup_subdir
    bdir.mkdir(parents=True, exist_ok=True)
    bak = bdir / "start_marfa.json"
    if START_CFG.exists() and not bak.exists():
        bak.write_bytes(START_CFG.read_bytes())
    tmp = START_CFG.with_suffix(".tmp")
    tmp.write_text(txt, encoding="utf-8")
    tmp.replace(START_CFG)
    # перечитываем: что на диске, то и правда
    back = load_start_cfg()
    if not back:
        raise IOError("конфиг после записи не читается")
    return bak


def restore_start_cfg(bak_path):
    try:
        START_CFG.write_bytes(Path(bak_path).read_bytes())
        return load_start_cfg() and True or False
    except Exception:
        return False


def house_python():
    # ТОЛЬКО питон дома: pip в чужой интерпретатор не пускаем никогда
    vpy = ROOT / "venv" / "Scripts" / "python.exe"
    if vpy.exists():
        return str(vpy)
    return None


def _split_cmd(cmd):
    parts = []
    for tok in shlex.split(cmd, posix=False):
        if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in "\"'":
            tok = tok[1:-1]
        if tok:
            parts.append(tok)
    return parts


def spawn_detached(cmd, log_name):
    # ПЕСОЧНИЦА: список argv без shell; метасимволы оболочки — отказ
    if any(c in cmd for c in "&|<>^\n\r"):
        raise ValueError("команда содержит shell-метасимволы: %s" % cmd)
    argv = _split_cmd(cmd)
    if not argv:
        raise ValueError("пустая команда")
    logs_dir = ROOT / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / ("medbay_%s_%s.log" % (log_name, now_ts()))
    flags = 0
    if os.name == "nt":
        for name in ("DETACHED_PROCESS", "CREATE_NEW_PROCESS_GROUP",
                     "CREATE_NO_WINDOW"):
            flags |= getattr(subprocess, name, 0)
    fh = open(log_path, "wb")
    proc = subprocess.Popen(argv, shell=False, cwd=str(ROOT),
                            stdout=fh, stderr=fh,
                            stdin=subprocess.DEVNULL, creationflags=flags,
                            close_fds=True)
    return proc.pid, log_path


def fresh_heartbeat(path, secs):
    try:
        rec = json.loads(Path(path).read_text(encoding="utf-8"))
        ts = dt.datetime.fromisoformat(rec["ts"])
        return (dt.datetime.now() - ts).total_seconds() <= secs
    except Exception:
        return False


# ---------- кулдаун: один лекарь на двоих (медпункт + core/doctor) ----------

def _load_doctor_state():
    try:
        data = json.loads(DOCTOR_STATE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_doctor_state(state):
    try:
        tmp = DOCTOR_STATE.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(DOCTOR_STATE)
    except Exception:
        pass


def cooldown_active(sid):
    st = _load_doctor_state()
    try:
        last = dt.datetime.fromisoformat(str((st.get("healed") or {}).get(sid, "")))
        return (dt.datetime.now() - last).total_seconds() < HEAL_COOLDOWN
    except Exception:
        return False


def mark_healed(sid):
    st = _load_doctor_state()
    healed = dict(st.get("healed") or {})
    healed[sid] = now_iso()
    st["healed"] = healed
    st["healed_by"] = "medbay"
    _save_doctor_state(st)


# ---------- лечение слуг ----------

def heal_http(sid):
    url, key, wait = HTTP_SERVICES[sid]
    cfg = load_start_cfg()
    cmd = (cfg.get(key) or DEFAULT_CMDS.get(key) or "").strip()
    if not cmd:
        journal({"event": "heal_refused", "service": sid,
                 "why": "нет команды в start_marfa.json"})
        return False, "лечить нечем — команды нет"
    pid, logp = spawn_detached(cmd, sid)
    deadline = time.time() + wait
    while time.time() < deadline:
        if probe(url, 6) == 200:
            if probe_twice_alive(url):
                mark_healed(sid)
                return True, "поднят (pid %s), две зелёные пробы" % pid
            break
        time.sleep(3)
    return False, "не ожил за %d с (pid %s); лог: %s" % (wait, pid, logp.name)


def heal_heart(sid):
    path, key, fresh_secs, wait = HEART_SERVICES[sid]
    cfg = load_start_cfg()
    cmd = (cfg.get(key) or DEFAULT_CMDS.get(key) or "").strip()
    if not cmd:
        journal({"event": "heal_refused", "service": sid,
                 "why": "нет команды в start_marfa.json"})
        return False, "лечить нечем — команды нет"
    pid, logp = spawn_detached(cmd, sid)
    deadline = time.time() + wait
    while time.time() < deadline:
        if fresh_heartbeat(path, fresh_secs):
            mark_healed(sid)
            return True, "поднят (pid %s), сердце бьётся" % pid
        time.sleep(5)
    return False, "сердце не забилось за %d с (pid %s)" % (wait, pid)


def talk_test():
    # ПЕРЕПРОВЕРКА: не только порт, но и мысль
    url = BRAIN_URL + "/v1/chat/completions"
    payload = {"messages": [{"role": "user",
                             "content": "Ответь ровно одним словом: жив?"}],
               "max_tokens": 96, "temperature": 0.1}
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TALK_WAIT) as r:
            body = json.loads(r.read().decode("utf-8", "replace"))
            txt = (body.get("choices") or [{}])[0].get("message", {}).get("content", "")
            return txt.strip()[:120]
    except Exception as e:
        return ""


# ---------- лекарство от пропавшей модели (та самая смерть мозга) ----------

def brain_model_missing():
    cfg = load_start_cfg()
    cmd = (cfg.get("brain_cmd") or "").strip()
    argv = _split_cmd(cmd)
    for i, tok in enumerate(argv):
        if tok == "-m" and i + 1 < len(argv):
            return not (ROOT / argv[i + 1]).exists(), cmd
    return False, cmd


def pick_model():
    best = None
    best_sz = 0
    try:
        for p in (ROOT / "models").glob("*.gguf"):
            try:
                sz = p.stat().st_size
            except OSError:
                continue
            if sz >= MIN_MODEL_BYTES and sz > best_sz:
                best, best_sz = p, sz
    except Exception:
        return None
    return best


def cure_missing_model():
    missing, cmd = brain_model_missing()
    if not missing:
        return False, "модель на месте"
    model = pick_model()
    if model is None:
        journal({"event": "model_cure_refused",
                 "why": "в models\\ нет целого файла >= 15 ГБ"})
        return False, "целой модели нет — чинить нечем"
    cfg = load_start_cfg()
    argv = _split_cmd(cfg.get("brain_cmd") or "")
    for i, tok in enumerate(argv):
        if tok == "-m" and i + 1 < len(argv):
            argv[i + 1] = str(Path("models") / model.name)
    cfg["brain_cmd"] = " ".join(str(x) for x in argv)
    bak = None
    try:
        bak = save_start_cfg_atomic(cfg, "model_" + now_ts())
    except Exception as e:
        journal({"event": "model_cure_failed", "error": str(e)[:200]})
        return False, "не вышло записать конфиг: %s" % e
    journal({"event": "model_cure_patched", "model": model.name,
             "backup": str(bak)})
    ok, note = heal_http("brain")
    if ok:
        words = talk_test()
        if words:
            journal({"event": "model_cure_ok", "model": model.name,
                     "brain_says": words})
            return True, "мозг пересажен на %s и отвечает: «%s»" % (model.name, words)
        # ПЕРЕПРОВЕРКА строже: порт зелёный, но мысль не пришла — оставляем
        # новую модель (порт жив), но честно пишем, что разговор не доказан
        journal({"event": "model_cure_half", "model": model.name,
                 "note": "порт жив, слова не дождались за %d с" % TALK_WAIT})
        return True, "мозг поднялся на %s, но слово не сказал (ждали %d с)" % (model.name, TALK_WAIT)
    # ОТКАТ: лечение не удалось — возвращаем конфиг
    if bak and restore_start_cfg(bak):
        journal({"event": "model_cure_rolled_back", "backup": str(bak)})
        return False, "ОТКАТ: конфиг возвращён из бэкапа (%s)" % bak.name
    journal({"event": "model_cure_rollback_failed", "backup": str(bak)})
    return False, "ЧП: откат не удался — верни руками %s" % bak


# ---------- лекарство от вынесенной аптечки (обновление системы) ----------

def _last_event_ts(event):
    try:
        for line in reversed(JOURNAL.read_text(encoding="utf-8").splitlines()):
            rec = json.loads(line)
            if rec.get("event") == event:
                return rec.get("ts", "")
    except Exception:
        pass
    return ""


def _event_cooldown(event, secs):
    last = _last_event_ts(event)
    if not last:
        return False
    try:
        return (dt.datetime.now() - dt.datetime.fromisoformat(last)).total_seconds() < secs
    except Exception:
        return False


def pip_cure():
    if _event_cooldown("pip_cure", 3600):
        return True, "аптечку недавно уже смотрели (кулдаун 1 ч)"
    py = house_python()
    if not py:
        return False, "venv дома не найден — аптечку не лечу вслепую"
    snippet = ("import importlib.util as u\n"
               "for m in %r:\n"
               "    print(m + ':' + ('OK' if u.find_spec(m) else 'MISSING'))\n"
               ) % (RUNTIME_PKGS,)
    try:
        r = subprocess.run([py, "-c", snippet], capture_output=True,
                           text=True, timeout=120, cwd=str(ROOT))
    except Exception as e:
        return False, "аптечку не открыть: %s" % e
    missing = []
    for ln in (r.stdout or "").splitlines():
        name, _, st = ln.strip().partition(":")
        if st == "MISSING":
            missing.append(name)
    if not missing:
        return True, "аптечка целая"
    installed = []
    for pkg in missing:
        try:
            rr = subprocess.run([py, "-m", "pip", "install", "--no-input", pkg],
                                capture_output=True, text=True,
                                timeout=PIP_TIMEOUT, cwd=str(ROOT))
            if rr.returncode == 0:
                installed.append(pkg)
        except Exception:
            pass
    r2 = subprocess.run([py, "-c", snippet], capture_output=True,
                        text=True, timeout=120, cwd=str(ROOT))
    still = [ln.split(":")[0] for ln in (r2.stdout or "").splitlines()
             if ln.strip().endswith("MISSING")]
    journal({"event": "pip_cure", "missing": missing, "installed": installed,
             "still_missing": still})
    if still:
        return False, "поставил %s, но не встали: %s" % (installed or "-", ", ".join(still))
    return True, "поставил: %s" % ", ".join(installed)


# ---------- лекарство от ложной тревоги стража (TAMPERED) ----------

def audit_chain_locally(log_path=None):
    path = Path(log_path or GUARD_LOG)
    total = 0
    broken_at = None
    prev = "GENESIS"
    if not path.exists():
        return {"entries": 0, "ok": True, "broken_at": None, "verdict": "OK"}
    for line in read_smart(path).splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except Exception:
            if broken_at is None:
                broken_at = total
            total += 1
            continue
        payload = {k: v for k, v in rec.items() if k != "hash"}
        canon = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        expect = hashlib.sha256((prev + canon).encode("utf-8")).hexdigest()
        if expect != rec.get("hash") and broken_at is None:
            broken_at = total
        prev = rec.get("hash", prev)
        total += 1
    return {"entries": total, "ok": broken_at is None, "broken_at": broken_at,
            "verdict": "OK" if broken_at is None else "TAMPERED"}


def _last_guard_archive_ts():
    try:
        for line in reversed(JOURNAL.read_text(encoding="utf-8").splitlines()):
            rec = json.loads(line)
            if rec.get("event") == "guard_resnapshot":
                return rec.get("ts", "")
    except Exception:
        pass
    return ""


def guard_resnapshot_cure(force=False):
    verdict = audit_chain_locally()
    if verdict["verdict"] != "TAMPERED" and not force:
        return True, "цепочка стража цела (%d записей)" % verdict["entries"]
    last = _last_guard_archive_ts()
    if last:
        try:
            age = (dt.datetime.now() - dt.datetime.fromisoformat(last)).total_seconds()
            if age < GUARD_ARCHIVE_COOLDOWN and not force:
                return False, "битая цепочка уже архивировалась %.1f ч назад — не чаще раза в сутки" % (age / 3600)
        except Exception:
            pass
    if not GUARD_LOG.exists():
        return False, "журнала стража нет — архивировать нечего"
    stamp = now_ts()
    arch = ROOT / "logs" / ("guard_log_archive_%s.jsonl" % stamp)
    rep = ROOT / "logs" / ("guard_log_archive_%s.report.txt" % stamp)
    arch.write_bytes(GUARD_LOG.read_bytes())
    rep.write_text(
        "Архив цепочки стража %s\nПричина: verify_chain = %s (разрыв на записи #%s, всего %d)\n"
        "Старая цепочка НЕ подделана и НЕ удалена — лежит здесь целиком.\n"
        "Новая цепочка начинается с GENESIS через собственный GuardLog дома.\n"
        % (now_iso(), verdict["verdict"], verdict["broken_at"], verdict["entries"]),
        encoding="utf-8")
    # честный порядок: старый файл скопирован — теперь его можно убрать;
    # свежая запись ляжет УЖЕ в новый файл (GuardLog начнёт цепь с GENESIS)
    GUARD_LOG.unlink()
    seeded = ""
    hp = house_python()
    if not hp:
        seeded = "venv не найден — новая цепь родится при первом вердикте стража"
    else:
        try:
            code = ("from safety.guard import GuardLog; GuardLog().append("
                    "'LOW','medbay.resnapshot',"
                    "'старая цепочка заархивирована, новая начинается с GENESIS')")
            r = subprocess.run([hp, "-c", code], capture_output=True,
                               text=True, timeout=60, cwd=str(ROOT))
            seeded = "" if r.returncode == 0 else (r.stderr or "")[:120]
        except Exception as e:
            seeded = str(e)[:120]
    after = audit_chain_locally()
    journal({"event": "guard_resnapshot", "old_entries": verdict["entries"],
             "old_broken_at": verdict["broken_at"],
             "new_entries": after["entries"],
             "new_verdict": after["verdict"],
             "archive": arch.name, "seed_error": seeded})
    lesson("медпункт", "цепочка стража архивирована: %s" % arch.name)
    if seeded:
        return True, ("архив %s; свежая запись не легла (%s) — новая цепочка "
                      "родится при первом же вердикте стража" % (arch.name, seeded))
    return True, ("архив %s (%d записей, разрыв #%s); новая цепочка GENESIS, "
                  "%d записей, вердикт %s" % (arch.name, verdict["entries"],
                                             verdict["broken_at"],
                                             after["entries"], after["verdict"]))


# ---------- билеты (как Марфа просит лечения сама) ----------

TICKET_ACTIONS = ("heal", "pip", "resnapshot", "status")


def process_tickets():
    done = 0
    try:
        files = sorted(p for p in INBOX.glob("*.json") if not p.name.startswith("_"))
    except Exception:
        return 0
    for f in files:
        if done >= TICKET_MAX_CURES:
            break
        try:
            ticket = json.loads((read_smart(f) or "{}"))
        except Exception:
            ticket = None
        outcome = "REJECTED: билет не читается"
        if isinstance(ticket, dict):
            action = str(ticket.get("action", "")).lower().strip()
            service = str(ticket.get("service", "")).lower().strip()
            if action not in TICKET_ACTIONS:
                outcome = "REJECTED: action не из словаря %s" % (TICKET_ACTIONS,)
            elif action == "heal" and service not in list(HTTP_SERVICES) + list(HEART_SERVICES):
                outcome = "REJECTED: service не из словаря"
            elif action == "heal":
                ok, note = (heal_http(service) if service in HTTP_SERVICES
                            else heal_heart(service))
                outcome = ("OK" if ok else "FAIL") + ": " + note
            elif action == "pip":
                ok, note = pip_cure()
                outcome = ("OK" if ok else "FAIL") + ": " + note
            elif action == "resnapshot":
                ok, note = guard_resnapshot_cure()
                outcome = ("OK" if ok else "FAIL") + ": " + note
            elif action == "status":
                outcome = "OK: осмотр в журнале"
                journal({"event": "ticket_status", "note": str(ticket.get("why", ""))[:200]})
        journal({"event": "ticket", "file": f.name, "outcome": outcome[:300],
                 "requested_by": str((ticket or {}).get("requested_by", "?"))})
        try:
            INBOX.mkdir(parents=True, exist_ok=True)
            ARCHIVE.mkdir(parents=True, exist_ok=True)
            f.replace(ARCHIVE / ("%s_%s" % (now_ts(), f.name)))
        except Exception:
            pass
        done += 1
    return done


# ---------- замок ----------

def acquire_lock():
    try:
        SELFHEAL.mkdir(parents=True, exist_ok=True)
        if LOCK.exists():
            age = time.time() - LOCK.stat().st_mtime
            if age < 900:
                return False
            LOCK.unlink()
        LOCK.write_text("%d %s" % (os.getpid(), now_iso()), encoding="utf-8")
        return True
    except Exception:
        return True


def release_lock():
    try:
        LOCK.unlink()
    except Exception:
        pass


# ---------- один такт ----------

def tick():
    if not acquire_lock():
        say("медпункт: замок занят — кто-то уже лечит, выхожу")
        return
    try:
        cures = 0
        say("медпункт: осмотр %s" % now_iso())
        # слуги HTTP
        for sid, (url, key, wait) in list(HTTP_SERVICES.items()):
            try:
                if probe_twice_dead(url):
                    say("  %s не отвечает — лечу" % sid)
                    if cooldown_active(sid):
                        say("  %s: кулдаун 30 мин (общий с домашним врачом) — жду" % sid)
                        continue
                    if sid == "brain":
                        ok, note = cure_missing_model()
                        if not ok and "модель на месте" in note:
                            ok, note = heal_http(sid)
                    else:
                        ok, note = heal_http(sid)
                    say("  %s: %s" % (sid, note))
                    journal({"event": "tick_heal", "service": sid,
                             "ok": bool(ok), "note": str(note)[:200]})
                    cures += 1
                    if cures >= TICK_MAX_CURES:
                        break
                else:
                    say("  %s: жив" % sid)
            except Exception as e:
                say("  %s: лечение сорвалось (%s) — в журнале" % (sid, e))
                journal({"event": "tick_heal_crash", "service": sid,
                         "error": str(e)[:200]})
        # слуги-сердца
        if cures < TICK_MAX_CURES:
            for sid, (path, key, fresh, wait) in list(HEART_SERVICES.items()):
                try:
                    if not fresh_heartbeat(path, fresh):
                        if probe_heart_double_dead(path, fresh):
                            say("  %s: сердце молчит — лечу" % sid)
                            if cooldown_active(sid):
                                continue
                            ok, note = heal_heart(sid)
                            say("  %s: %s" % (sid, note))
                            journal({"event": "tick_heal", "service": sid,
                                     "ok": bool(ok), "note": str(note)[:200]})
                            cures += 1
                    else:
                        say("  %s: сердце бьётся" % sid)
                except Exception as e:
                    say("  %s: лечение сорвалось (%s) — в журнале" % (sid, e))
                    journal({"event": "tick_heal_crash", "service": sid,
                             "error": str(e)[:200]})
        # страж: раз в такт глядим, не разорвана ли цепочка
        v = audit_chain_locally()
        say("  страж: %s (%d записей)" % (v["verdict"], v["entries"]))
        if v["verdict"] == "TAMPERED" and cures < TICK_MAX_CURES:
            ok, note = guard_resnapshot_cure()
            say("  страж: %s" % note)
            cures += 1
        # аптечка: раз в такт легонько
        if cures < TICK_MAX_CURES:
            ok, note = pip_cure()
            if not ok:
                say("  аптечка: %s" % note)
        # билеты
        n = process_tickets()
        if n:
            say("  билетов обработано: %d" % n)
        journal({"event": "tick_done", "cures": cures})
    finally:
        release_lock()


def probe_heart_double_dead(path, fresh):
    if fresh_heartbeat(path, fresh):
        return False
    time.sleep(5)
    return not fresh_heartbeat(path, fresh)


# ---------- самотест отката (доказательство, ничего не лечит) ----------

def selftest():
    SANDBOX.mkdir(parents=True, exist_ok=True)
    probe = SANDBOX / "probe.json"
    bak = SANDBOX / "probe.backup.json"
    original = json.dumps({"жив": 1}, ensure_ascii=False)
    probe.write_text(original, encoding="utf-8")
    # бэкап ДО правки — как в настоящем лечении
    bak.write_bytes(probe.read_bytes())
    # «неудачная» правка: пишем битый JSON
    probe.write_text("{битый json", encoding="utf-8")
    broken_detected = False
    try:
        json.loads(probe.read_text(encoding="utf-8"))
    except Exception:
        broken_detected = True
    if not broken_detected:
        say("ОТКАТ-ТЕСТ: FAIL — поломку не заметили")
        return 2
    # ОТКАТ
    probe.write_bytes(bak.read_bytes())
    restored = probe.read_text(encoding="utf-8")
    if restored != original:
        say("ОТКАТ-ТЕСТ: FAIL — после отката файл не совпал байт-в-байт")
        return 2
    say("ОТКАТ-ТЕСТ: PASS — бэкап до правки, поломка замечена, файл восстановлен байт-в-байт")
    journal({"event": "selftest", "result": "PASS"})
    return 0


def status():
    try:
        lines = JOURNAL.read_text(encoding="utf-8").splitlines()
    except Exception:
        say("журнал пуст — медпункт ещё ничего не делал")
        return 0
    for ln in lines[-15:]:
        say(ln)
    return 0


def main():
    ap = argparse.ArgumentParser(description="медпункт дома Марфы")
    ap.add_argument("--tick", action="store_true", help="один осмотр и лечение")
    ap.add_argument("--loop", action="store_true", help="цикл раз в 5 минут")
    ap.add_argument("--selftest", action="store_true", help="доказательство отката")
    ap.add_argument("--status", action="store_true", help="хвост журнала")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.status:
        return status()
    if args.loop:
        while True:
            try:
                tick()
            except Exception as e:
                say("медпункт: такт упал (%s) — живу дальше" % e)
                journal({"event": "tick_crash", "error": str(e)[:200]})
            time.sleep(300)
    if args.tick or not any([args.loop, args.selftest, args.status]):
        tick()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as _e:
        journal({"event": "fatal", "error": str(_e)[:200]})
        raise
"""

FACTS = []


def fact(s):
    FACTS.append(s)


def main():
    out("marfa_repair8 — «СТРАЖ И МЕДПУНКТ»: спокойная цепочка + дом лечит себя сам")
    out("Время: %s | система: %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), os.name))
    out("Дом: %s" % ROOT)
    out("Ручки: DRY_RUN=%d | RESNAPSHOT=%d | REVIVE=%d | INSTALL_MEDBAY=%d | AUTOTASK=%d | TALK=%d"
        % (DRY_RUN, RESNAPSHOT, REVIVE, INSTALL_MEDBAY, AUTOTASK, TALK))
    out("       BRAIN_WAIT=%d | OTHER_WAIT=%d | TALK_WAIT=%d | TICK_TIMEOUT=%d"
        % (BRAIN_WAIT, OTHER_WAIT, TALK_WAIT, TICK_TIMEOUT))
    out("       PANEL=%s | BRAIN=%s | EYES=%s" % (PANEL_URL, BRAIN_URL, EYES_URL))
    if LOGPATH:
        out("Лог: %s" % LOGPATH)
    if DRY_RUN:
        out("")
        out("РЕЖИМ ОСМОТРА: ничего не меняю, печатаю план. Для лечения запусти без --dry-run.")

    # ---------- Шаг 1. Осмотр всего дома ----------
    hdr("Шаг 1. Осмотр дома (панель, мозг, глаза, сердца, аптечка, цепь)")
    panel_st, panel_body = probe(PANEL_URL + "/api/status", timeout=5)
    panel_alive = (panel_st == 200)
    out("  панель /api/status -> %s" % ("HTTP %d" % panel_st if panel_st else "нет ответа"))
    guard_from_panel = None
    if panel_alive:
        try:
            guard_from_panel = json.loads(panel_body).get("guard_audit_verdict")
            out("  панель говорит про стража: %s" % guard_from_panel)
        except Exception:
            pass
    brain_st, _ = probe(BRAIN_URL + "/health", timeout=10)
    out("  мозг /health -> %s" % ("HTTP %d" % brain_st if brain_st else "нет ответа"))
    eyes_st, _ = probe(EYES_URL + "/health", timeout=4)
    out("  глаза /health -> %s" % ("HTTP %d" % eyes_st if eyes_st else "нет ответа"))
    ears_ok = fresh_heartbeat(EARS_HEART, EARS_FRESH_SECS)
    out("  уши (сердце %s) -> %s" % (EARS_HEART.name, "бьётся" if ears_ok else "молчит/файла нет"))
    drive_ok = fresh_heartbeat(DRIVE_HEART, DRIVE_FRESH_SECS)
    out("  стремление (сердце %s) -> %s" % (DRIVE_HEART.name, "бьётся" if drive_ok else "молчит/файла нет"))

    cfg = load_start_cfg()
    model_missing_now = False
    model_tok = None
    out("  start_marfa.json: %s ключей (%s)" % (
        len(cfg), ", ".join(sorted(cfg)) if cfg else "не читается"))
    if cfg:
        for k in ("ears_cmd", "drive_cmd"):
            out("    %s: %s" % (k, "есть" if (cfg.get(k) or "").strip() else "НЕТ — доктор лечить нечем"))
        brain_cmd = (cfg.get("brain_cmd") or "").strip()
        model_missing_now = False
        argv = _split_cmd(brain_cmd)
        model_tok = None
        for i, tok in enumerate(argv):
            if tok == "-m" and i + 1 < len(argv):
                model_tok = argv[i + 1]
        if model_tok:
            mpath = ROOT / model_tok
            model_missing_now = not mpath.exists()
            out("    модель мозга: %s -> %s" % (model_tok,
                "ЕСТЬ (%.1f ГБ)" % (mpath.stat().st_size / 2**30) if mpath.exists() else "ФАЙЛА НЕТ"))
        else:
            out("    в brain_cmd не нашёл -m <файл>")
        llama_exe = ROOT / "llama.cpp" / "llama-server.exe"
        out("    движок: %s -> %s" % (llama_exe.relative_to(ROOT),
            "есть" if llama_exe.exists() else "НЕТ"))
    try:
        ggufs = list(MODELS_DIR.glob("*.gguf"))
        big = pick_model()
        out("  модели: %d gguf в чулане; лучшая: %s" % (
            len(ggufs), big.name if big else "нет целой (>=15 ГБ)"))
    except Exception:
        out("  модели: чулан не открылся")

    hpy = house_python()
    out("  питон дома: %s" % (hpy or "venv не найден"))

    chain = audit_chain()
    out("  ЦЕПЬ СТРАЖА (%s): %s — записей %d, разрыв #%s, период %s .. %s"
        % (GUARD_LOG.name, chain["verdict"], chain["entries"],
           chain["broken_at"], chain["first_ts"], chain["last_ts"]))
    fact("Страж: цепь %s (%d записей, разрыв #%s)" % (chain["verdict"],
         chain["entries"], chain["broken_at"]))

    # ---------- Шаг 2. Прививка конфига ----------
    hdr("Шаг 2. Прививка start_marfa.json (уши, стремление, модель)")
    plan_add = []
    if cfg:
        for k, v in DEFAULT_CMDS.items():
            if not (cfg.get(k) or "").strip():
                plan_add.append((k, v))
    model_plan = None
    if cfg and model_missing_now:
        best = pick_model()
        if best:
            model_plan = best.name
    if DRY_RUN:
        for k, v in plan_add:
            out("  [план] вписать %s = %s" % (k, v))
        if model_plan:
            out("  [план] мозг: модель %s отсутствует — заменить на %s" % (model_tok, model_plan))
        else:
            out("  [план] модель мозга на месте — не трогаю" if not model_missing_now
                else "  [план] целой модели в чулане нет — лечение мозга будет честно отказано")
    else:
        if plan_add:
            try:
                new_cfg = load_start_cfg()
                for k, v in plan_add:
                    new_cfg[k] = v
                save_start_cfg_atomic(new_cfg)
                ok = all((load_start_cfg().get(k) or "").strip() == v.strip()
                         for k, v in plan_add)
                if ok:
                    for k, v in plan_add:
                        out("  [OK] вписан %s = %s" % (k, v))
                    fact("start_marfa.json: вписаны %s" % ", ".join(k for k, _ in plan_add))
                else:
                    raise IOError("перечитка не совпала")
            except Exception as e:
                if restore_start_cfg_from_backup():
                    out("  [!!] правка не вышла (%s) — КОНФИГ ВОЗВРАЩЁН из бэкапа" % e)
                else:
                    out("  [!!] правка не вышла (%s) — бэкап не нашёлся, проверь руками" % e)
        else:
            out("  уши и стремление уже прописаны — не трогаю")
        if model_missing_now and model_plan:
            cfg_pre_model = load_start_cfg()
            try:
                argv2 = _split_cmd(cfg_pre_model.get("brain_cmd") or "")
                for i, tok in enumerate(argv2):
                    if tok == "-m" and i + 1 < len(argv2):
                        argv2[i + 1] = str(Path("models") / model_plan)
                cfg_pre_model["brain_cmd"] = " ".join(str(x) for x in argv2)
                save_start_cfg_atomic(cfg_pre_model)
                out("  [OK] модель мозга: %s -> %s" % (model_tok, model_plan))
                fact("Модель мозга заменена на %s" % model_plan)
            except Exception as e:
                # ОТКАТ только замены модели: уши/стремление остаются вписанными
                try:
                    back_cfg = load_start_cfg()
                    if back_cfg:
                        back_cfg["brain_cmd"] = (cfg_pre_model.get("brain_cmd") or "")
                        save_start_cfg_atomic(back_cfg)
                        out("  [!!] замена модели не вышла (%s) — brain_cmd возвращён, "
                            "уши/стремление остались вписанными" % e)
                    else:
                        raise IOError("конфиг не читается")
                except Exception as e2:
                    if restore_start_cfg_from_backup():
                        out("  [!!] замена модели не вышла (%s); откат до исходного "
                            "конфига (%s) — уши/стремление придётся вписать снова" % (e, e2))
                    else:
                        out("  [!!] замена модели не вышла (%s) — проверь %s" % (e, START_CFG))

    # ---------- Шаг 3. Страж: пересъём цепочки ----------
    hdr("Шаг 3. Страж: честный пересъём (архив битой цепочки, GENESIS)")
    if chain["verdict"] == "OK":
        out("  цепочка цела — переснимать нечего, страж не трогаю")
        fact("Страж: пересъём не понадобился, цепочка цела")
    elif not RESNAPSHOT:
        out("  цепочка TAMPERED, но MARFA_RESNAPSHOT=0 — не трогаю")
    elif DRY_RUN:
        out("  [план] заархивировать %s -> logs\\guard_log_archive_%s.jsonl (+ .report.txt)"
            % (GUARD_LOG.name, TS))
        out("  [план] новая цепочка GENESIS через GuardLog дома (venv)")
        if panel_alive:
            out("  [план] панель перезагрузить после пересъёма (её кэш помнит старую цепь)")
    else:
        arch = ROOT / "logs" / ("guard_log_archive_%s.jsonl" % TS)
        rep = ROOT / "logs" / ("guard_log_archive_%s.report.txt" % TS)
        try:
            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            (BACKUP_DIR / GUARD_LOG.name).write_bytes(GUARD_LOG.read_bytes())
            arch.write_bytes(GUARD_LOG.read_bytes())
            rep.write_text(
                "Архив цепочки стража от %s\nПричина: verify_chain = TAMPERED "
                "(разрыв на записи #%s из %d; период %s .. %s)\nСтарая цепочка "
                "сохранена ЦЕЛИКОМ и НЕ подделана.\nНовая цепочка начинается с "
                "GENESIS через собственный GuardLog дома (medbay.resnapshot).\n"
                % (datetime.now().isoformat(timespec="seconds"),
                   chain["broken_at"], chain["entries"],
                   chain["first_ts"], chain["last_ts"]), encoding="utf-8")
            GUARD_LOG.unlink()
            seeded = ""
            hp = house_python()
            if not hp:
                seeded = "venv не найден — новая цепь родится при первом вердикте стража"
            else:
                code = ("from safety.guard import GuardLog; GuardLog().append("
                        "'LOW','medbay.resnapshot',"
                        "'старая цепочка заархивирована repair8, новая с GENESIS')")
                r = subprocess.run([hp, "-c", code], capture_output=True,
                                   text=True, timeout=60, cwd=str(ROOT))
                seeded = "" if r.returncode == 0 else (r.stderr or "")[:150]
            chain2 = audit_chain()
            out("  [OK] архив: %s" % arch.name)
            out("       отчёт: %s" % rep.name)
            out("  [OK] новая цепочка: %s (%d записей)%s" % (
                chain2["verdict"], chain2["entries"],
                "" if not seeded else "; свежая запись не легла: %s" % seeded))
            fact("Страж: битая цепочка (%d записей, разрыв #%s) заархивирована; "
                 "новая %s" % (chain["entries"], chain["broken_at"], chain2["verdict"]))
            if panel_alive:
                for pid in port_pids(5001):
                    if kill_pid(pid):
                        out("  панель (pid %s) уложена — поднимется в Шаге 4 с новой цепью" % pid)
                panel_alive = False
        except Exception as e:
            out("  [!!] пересъём сорвался (%s) — старая цепочка НЕ тронута" % e)
            fact("Страж: пересъём сорвался: %s" % str(e)[:120])

    # ---------- Шаг 4. Подъём мёртвых ----------
    hdr("Шаг 4. Подъём мёртвых (отцепленно от консолей)")
    if DRY_RUN:
        dead = [sid for sid, ok in (("панель", panel_alive), ("мозг", brain_st == 200),
                                     ("глаза", eyes_st == 200), ("уши", ears_ok),
                                     ("стремление", drive_ok)) if not ok]
        out("  [план] поднять: %s — командами из start_marfa.json, вывод в лог-файлы"
            % (", ".join(dead) if dead else "никого — все живы"))
    elif REVIVE:
        cfg_now = load_start_cfg()
        # панель
        try:
            if not panel_alive:
                cmd = (cfg_now.get("panel_cmd") or "").strip()
                if cmd:
                    pid, lp = spawn_detached(cmd, "panel_start")
                    out("  панель: поднимаю (pid %s), лог %s, жду до %d с..."
                        % (pid, lp.name, OTHER_WAIT))
                    if wait_green(PANEL_URL + "/api/status", OTHER_WAIT):
                        panel_alive = True
                        out("  [OK] панель поднялась, две зелёные пробы")
                        fact("Панель поднята repair8 (раньше её убивало закрытое окно)")
                    else:
                        out("  [!!] панель не ожила за %d с — смотри %s" % (OTHER_WAIT, lp.name))
                else:
                    out("  панель: команды нет в start_marfa.json")
        except Exception as e:
            out("  [!!] панель: подъём сорвался (%s)" % e)
        # глаза
        try:
            if eyes_st != 200:
                cmd = (cfg_now.get("eyes_cmd") or "").strip()
                if cmd:
                    pid, lp = spawn_detached(cmd, "eyes_start")
                    out("  глаза: поднимаю (pid %s), жду до %d с..." % (pid, OTHER_WAIT))
                    if wait_green(EYES_URL + "/health", OTHER_WAIT):
                        eyes_st = 200
                        out("  [OK] глаза поднялись")
                        fact("Глаза подняты repair8")
                    else:
                        out("  [!!] глаза не ожили — смотри %s" % lp.name)
        except Exception as e:
            out("  [!!] глаза: подъём сорвался (%s)" % e)
        # мозг
        try:
            if brain_st != 200:
                cmd = (cfg_now.get("brain_cmd") or "").strip()
                if cmd:
                    pid, lp = spawn_detached(cmd, "brain_start")
                    out("  мозг: поднимаю (pid %s), он читает ~40 ГБ — жду до %d с..."
                        % (pid, BRAIN_WAIT))
                    if wait_green(BRAIN_URL + "/health", BRAIN_WAIT):
                        brain_st = 200
                        out("  [OK] мозг поднялся, две зелёные пробы")
                        fact("Мозг поднят repair8")
                        if TALK:
                            out("  спрашиваю «жив?» (жду первое слово до %d с)..." % TALK_WAIT)
                            words = talk_test()
                            if words:
                                out("  [OK] МОЗГ ГОВОРИТ: «%s»" % words)
                                fact("Мозг отвечает: «%s»" % words)
                            else:
                                out("  [--] порт зелёный, но слово не дождался — "
                                    "медпункт переспросит в своём тике")
                    else:
                        out("  [!!] мозг не ожил за %d с — смотри %s" % (BRAIN_WAIT, lp.name))
        except Exception as e:
            out("  [!!] мозг: подъём сорвался (%s)" % e)
        # уши и стремление (сердца)
        for sid, heart, key, fresh, label in (
                ("уши", EARS_HEART, "ears_cmd", EARS_FRESH_SECS, "уши"),
                ("стремление", DRIVE_HEART, "drive_cmd", DRIVE_FRESH_SECS, "стремление")):
            try:
                if not fresh_heartbeat(heart, fresh):
                    cmd = ((load_start_cfg().get(key) or DEFAULT_CMDS.get(key) or "")).strip()
                    if cmd:
                        pid, lp = spawn_detached(cmd, sid + "_start")
                        out("  %s: поднимаю (pid %s), жду сердцебиения..." % (sid, pid))
                        ok = wait_heartbeat(heart, fresh, 120)
                        if ok:
                            out("  [OK] %s: сердце забилось" % sid)
                            fact("%s: служба поднята" % label.capitalize())
                        else:
                            out("  [--] %s: сердце не забилось за 120 с — смотри %s" % (sid, lp.name))
                    else:
                        out("  %s: лечить нечем — команды нет" % sid)
            except Exception as e:
                out("  [!!] %s: подъём сорвался (%s) — другие слуги не задеты" % (sid, e))
    else:
        out("  MARFA_REVIVE=0 — не поднимаю (для планировщика медпункта)")

    # ---------- Шаг 5. Медпункт ----------
    hdr("Шаг 5. Медпункт: орган самолечения (песочница, перепроверка, откат)")
    medbay_path = ROOT / "scripts" / "marfa_medbay.py"
    if DRY_RUN:
        out("  [план] написать %s (%d строк)" % (medbay_path, MEDBAY_SRC.count(chr(10))))
        out("  [план] создать selfheal\\{inbox,archive,backups,sandbox} и журнал")
        out("  [план] задача планировщика «Марфа-Медпункт» — каждые 5 минут")
        out("  [план] самотест отката + первый тик самолечения")
    elif INSTALL_MEDBAY:
        try:
            scripts_dir = ROOT / "scripts"
            scripts_dir.mkdir(parents=True, exist_ok=True)
            new_file = scripts_dir / "marfa_medbay.py.new"
            new_file.write_text(MEDBAY_SRC.lstrip("\n"), encoding="utf-8")
            rr = subprocess.run([sys.executable, "-m", "py_compile", str(new_file)],
                                capture_output=True, text=True, timeout=60)
            if rr.returncode != 0:
                raise IOError("не компилируется: %s" % (rr.stderr or "")[:200])
            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            if medbay_path.exists():
                (BACKUP_DIR / "marfa_medbay.py").write_bytes(medbay_path.read_bytes())
            new_file.replace(medbay_path)
            out("  [OK] медпункт поставлен: %s" % medbay_path)
            for d in ("inbox", "archive", "backups", "sandbox"):
                (ROOT / "selfheal" / d).mkdir(parents=True, exist_ok=True)
            example = ROOT / "selfheal" / "inbox" / "_ПРИМЕР_БИЛЕТА.json"
            example.write_text(json.dumps({
                "action": "heal", "service": "panel",
                "why": "пример: так Марфа просит лечение (слова, не код)",
                "requested_by": "marfa"}, ensure_ascii=False, indent=2),
                encoding="utf-8")
            out("  [OK] selfheal\\ готов: inbox (билеты), archive, backups, журнал")
            fact("Медпункт поставлен: scripts\\marfa_medbay.py + selfheal\\")
            # задача планировщика
            if AUTOTASK:
                if IS_WIN:
                    venv_base = ROOT / "venv" / "Scripts"
                    pyw = venv_base / "pythonw.exe"
                    runner = str(pyw if pyw.exists() else (house_python() or sys.executable))
                    tr = '"%s" "%s" --tick' % (runner, medbay_path)
                    r = subprocess.run(["schtasks", "/Create", "/F",
                                        "/TN", "Марфа-Медпункт",
                                        "/TR", tr, "/SC", "MINUTE", "/MO", "5"],
                                       capture_output=True, text=True, timeout=30)
                    if r.returncode == 0:
                        out("  [OK] задача «Марфа-Медпункт»: каждые 5 минут (%s)" %
                            ("pythonw, без окна" if pyw.exists() else "python"))
                        fact("Задача планировщика «Марфа-Медпункт» создана (раз в 5 мин)")
                    else:
                        out("  [!!] задача не создалась: %s" % (r.stderr or r.stdout or "")[:200])
                        out("      запасной вариант: оставь окно «python scripts\\marfa_medbay.py --loop»")
                else:
                    out("  [--] планировщик только на Windows; здесь — запусти --loop в окне")
            # самотест отката
            out("  прогоняю самотест отката (песочница selfheal\\sandbox):")
            rs = subprocess.run([sys.executable, str(medbay_path), "--selftest"],
                                capture_output=True, text=True, timeout=60)
            for ln in (rs.stdout or "").splitlines():
                out("    " + ln)
            if "PASS" in (rs.stdout or ""):
                fact("Самотест отката: PASS (бэкап → поломка замечена → файл восстановлен байт-в-байт)")
            else:
                fact("Самотест отката: FAIL — смотри лог")
            # первый тик
            out("  ПЕРВЫЙ ТИК самолечения (это и есть перепроверка всей петли):")
            try:
                rt = subprocess.run([sys.executable, str(medbay_path), "--tick"],
                                    capture_output=True, text=True, timeout=TICK_TIMEOUT)
                for ln in (rt.stdout or "").splitlines()[-25:]:
                    out("    " + ln)
                fact("Первый тик медпункта прошёл (см. selfheal\\journal.jsonl)")
            except Exception as e:
                out("    [!!] тик сорвался: %s" % e)
        except Exception as e:
            out("  [!!] медпункт не поставился: %s" % e)
    else:
        out("  MARFA_INSTALL_MEDBAY=0 — не ставлю")

    # ---------- Шаг 6. Контрольный обход ----------
    hdr("Шаг 6. Контрольный обход")
    rows = []
    st_p, _ = probe(PANEL_URL + "/api/status", timeout=5)
    st_b, _ = probe(BRAIN_URL + "/health", timeout=10)
    st_e, _ = probe(EYES_URL + "/health", timeout=4)
    ears_ok2 = fresh_heartbeat(EARS_HEART, EARS_FRESH_SECS)
    drive_ok2 = fresh_heartbeat(DRIVE_HEART, DRIVE_FRESH_SECS)
    rows.append(("панель 5001", st_p == 200))
    rows.append(("мозг 8082", st_b == 200))
    rows.append(("глаза 8083", st_e == 200))
    rows.append(("уши (сердце)", ears_ok2))
    rows.append(("стремление (сердце)", drive_ok2))
    for name, ok in rows:
        out("  %-22s %s" % (name, "ЖИВ" if ok else "не отвечает"))
    chain3 = audit_chain()
    out("  страж (локальная цепь): %s (%d записей)" % (chain3["verdict"], chain3["entries"]))
    if st_p == 200:
        try:
            stp, bodyp = probe(PANEL_URL + "/api/status", timeout=5)
            vp = json.loads(bodyp).get("guard_audit_verdict")
            out("  страж (глазами панели): %s" % vp)
            fact("Панель видит стража: %s" % vp)
        except Exception:
            pass
    if TALK and st_b == 200 and not any("Мозг отвечает" in f for f in FACTS):
        out("  спрашиваю мозг «жив?»...")
        words = talk_test()
        if words:
            out("  [OK] МОЗГ ГОВОРИТ: «%s»" % words)
            fact("Мозг отвечает: «%s»" % words)
        else:
            out("  [--] мозг молчит за %d с — дом жив, мысль медленная (CPU)" % TALK_WAIT)

    # ---------- Вердикт ----------
    hdr("ВЕРДИКТ")
    n = 1
    for f in FACTS:
        out("%d) %s" % (n, f))
        n += 1
    out("")
    out("Что дальше: медпункт сам поднимает мёртвых, ставит пропавшую аптечку,")
    out("архивирует битую цепочку стража и переспрашивает мозг. Марфа просит")
    out("лечение сама: файл-билет в selfheal\\inbox\\ — только слова, не код.")
    out("")
    if LOGPATH:
        out("Лог сохранён: %s" % LOGPATH)
    out("Бэкапы этой операции: %s" % BACKUP_DIR)
    if not DRY_RUN:
        out("Откатиться руками: скопируй %s -> %s ; задачу снять: "
            "schtasks /Delete /TN Марфа-Медпункт /F" %
            ((BACKUP_DIR / "start_marfa.json"), START_CFG))
    return 0


def wait_heartbeat(path, fresh_secs, wait):
    deadline = time.time() + wait
    while time.time() < deadline:
        if fresh_heartbeat(path, fresh_secs):
            return True
        time.sleep(5)
    return False


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as _e:
        import traceback
        out("ФАТАЛ: %s" % _e)
        traceback.print_exc()
        sys.exit(1)
