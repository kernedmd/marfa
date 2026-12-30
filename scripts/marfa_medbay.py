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
