#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
marfa_selfheal.py -- само-лечение дома Марфы (Windows, C:\\Marfa).

Страж не снимается -- ему открывается узкая дверь. Контракт:

  1) белый список: Марфа и watchdog могут запускать ТОЛЬКО сценарии
     из WHITELIST; всё остальное -- по-прежнему запрет;
  2) песочница: команды только списком argv (без shell), закреплённый
     рабочий каталог, урезанное окружение, таймаут, лог каждого действия;
     чужой exe песочница отказывается запускать в принципе;
  3) перепроверка: снимок дома ДО действия -> действие -> проверка ПОСЛЕ;
     любая регрессия ("был жив -- стал мёртв") считается провалом;
  4) автоткат: перед любым изменением -- бэкап в backup\\heal_*;
     при провале -- откат, перезапуск затронутого, повторная проверка;
     свой файл и файлы стража самолечение не трогает;
  5) fail-safe: 2 неудачи подряд или неудачный откат -- страж сам
     зажимается обратно (arm=false) и пишет HEAL_INCIDENT.md.

Режимы:
  test                       безопасный самотест песочницы/бэкапа/откатa (дом не трогает)
  init                       найти запускатели, вписать порт мозга, создать heal_policy.json
  check                      диагностика всего дома (только чтение)
  status                     журнал действий, лимиты, режим стража
  arm / disarm               ослабить / зажать стража (arm спросит подтверждение)
  fix <сценарий>             один сценарий из белого списка (так лечит сама Марфа)
  rollback <backup_dir>      откат из конкретного бэкапа (руки хозяина)
  watchdog                   один обход: проверить всё -> починить разрешённое ->
                             откатить при провале; ставить в планировщик раз в 5-10 мин

Белый список сценариев:
  restart_brain, restart_panel, restart_eyes,
  patch_model_path, pip_install_missing, brain_oom_fallback

Пример в планировщик (раз в 10 минут):
  schtasks /Create /F /SC MINUTE /MO 10 /TN "Marfa-samoheal" ^
    /TR "cmd /c cd /d C:\\Marfa && python marfa_selfheal.py watchdog"
  (подставь полный путь к python, если он не в PATH службы)

Журнал одной строкой: C:\\Marfa\\logs\\heal_report.log
Полные логи действий:   C:\\Marfa\\logs\\heal_*.log
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

IS_WIN = (os.name == "nt")
ROOT = Path(__file__).resolve().parent
LOGS = ROOT / "logs"
BACKUP = ROOT / "backup"
MODELS = ROOT / "models"
POLICY_PATH = ROOT / "heal_policy.json"
STATE_PATH = ROOT / "heal_state.json"
REPORT_PATH = LOGS / "heal_report.log"
INCIDENT_PATH = ROOT / "HEAL_INCIDENT.md"

TS = datetime.now().strftime("%Y%m%d_%H%M%S")
NOW_ISO = datetime.now().isoformat(timespec="seconds")

WHITELIST = [
    "restart_brain",
    "restart_panel",
    "restart_eyes",
    "patch_model_path",
    "pip_install_missing",
    "brain_oom_fallback",
]

DETACHED_FLAGS = 0
if IS_WIN and hasattr(subprocess, "DETACHED_PROCESS"):
    DETACHED_FLAGS = subprocess.DETACHED_PROCESS | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)


# --------------------------------------------------------------------------
# консоль: UTF-8 без падений + дублирование всего вывода в лог
# --------------------------------------------------------------------------

class _Tee(object):
    def __init__(self, *streams):
        self._streams = [s for s in streams if s is not None]

    def write(self, s):
        for st in self._streams:
            try:
                st.write(s)
                st.flush()
            except Exception:
                pass

    def flush(self):
        for st in self._streams:
            try:
                st.flush()
            except Exception:
                pass


def setup_console(mode):
    LOGS.mkdir(parents=True, exist_ok=True)
    log_path = LOGS / ("heal_%s_%s.log" % (TS, mode))
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    try:
        fh = open(log_path, "w", encoding="utf-8", errors="replace")
    except OSError:
        return None
    sys.stdout = _Tee(sys.__stdout__, fh)
    sys.stderr = _Tee(sys.__stderr__, fh)
    return log_path


# --------------------------------------------------------------------------
# политика стража и состояние
# --------------------------------------------------------------------------

def default_policy():
    return {
        "arm": False,
        "_note": "страж: arm=false -- строгий режим. Запусти init, проверь запускатели, затем arm.",
        "limits": {
            "max_actions_per_hour": 6,
            "max_consecutive_failures": 2,
            "min_free_gb": 10,
        },
        "services": {
            "brain": {
                "enabled": True,
                "command_from": "start_marfa.json",
                "health_url": "",
                "patience_sec": 600,
            },
            "panel": {
                "enabled": False,
                "launcher": "",
                "candidates": [],
                "health_url": "http://127.0.0.1:5001/api/status",
                "patience_sec": 90,
            },
            "eyes": {
                "enabled": False,
                "launcher": "",
                "candidates": [],
                "health_url": "http://127.0.0.1:8083/",
                "patience_sec": 90,
            },
        },
        "venv_python": "",
        "required_modules": ["flask", "requests", "torch", "chromadb", "openai", "vosk"],
        "model_preference": [
            "Qwen4-35B-A3B-Uncensored-AD-Q5_K_M.gguf",
            "Qwen4-35B-A3B-Uncensored-AD-IQ4_XS.gguf",
        ],
        "oom_plan": ["switch_model", "reduce_ngl_40"],
        "sandbox": {
            "allowed_executables": [
                "python.exe", "pip.exe", "taskkill.exe", "netstat.exe",
                "tasklist.exe", "llama-server.exe",
            ],
            "action_timeout_sec": 900,
            "extra_path": [],
            "env_keep": [],
        },
    }


def load_policy():
    loaded = {}
    if POLICY_PATH.exists():
        try:
            with open(POLICY_PATH, "r", encoding="utf-8-sig") as f:
                loaded = json.load(f)
        except Exception as e:
            print("heal_policy.json не читается (%r) -- беру умолчания" % e)
    return deep_merge(loaded, default_policy())


def deep_merge(dst, defaults):
    for k, v in defaults.items():
        if k not in dst:
            dst[k] = v
        elif isinstance(v, dict) and isinstance(dst.get(k), dict):
            deep_merge(dst[k], v)
    return dst


def save_policy(policy):
    POLICY_PATH.write_text(json.dumps(policy, ensure_ascii=False, indent=2), encoding="utf-8")


def load_state():
    if STATE_PATH.exists():
        try:
            with open(STATE_PATH, "r", encoding="utf-8-sig") as f:
                return json.load(f)
        except Exception:
            pass
    return {"actions": [], "consecutive_failures": 0}


def save_state(state):
    state["actions"] = state.get("actions", [])[-100:]
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def record_action(state, scenario, result, detail):
    state.setdefault("actions", []).append({
        "ts": datetime.now().isoformat(timespec="seconds"),
        "scenario": scenario,
        "result": result,
        "detail": (detail or "")[:200],
    })
    if result == "OK":
        state["consecutive_failures"] = 0
    else:
        state["consecutive_failures"] = state.get("consecutive_failures", 0) + 1
    save_state(state)


def actions_last_hour(state):
    cutoff = datetime.now() - timedelta(hours=1)
    n = 0
    for a in state.get("actions", []):
        try:
            if datetime.fromisoformat(a.get("ts", "")) >= cutoff:
                n += 1
        except ValueError:
            pass
    return n


def report(line):
    LOGS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(REPORT_PATH, "a", encoding="utf-8", errors="replace") as f:
        f.write("[%s] %s\n" % (stamp, line))
    print("[%s] %s" % (stamp, line))


# --------------------------------------------------------------------------
# страж: пропускать или нет
# --------------------------------------------------------------------------

def free_gb():
    try:
        return shutil.disk_usage(str(ROOT)).free / (1000 ** 3)
    except Exception:
        return 999.0


def guard_allows(policy, state, scenario):
    if scenario not in WHITELIST:
        return False, "сценарий '%s' не в белом списке стража" % scenario
    if not policy.get("arm"):
        return False, "страж в строгом режиме (arm=false): самолечение выключено"
    lim = policy.get("limits", {})
    if actions_last_hour(state) >= int(lim.get("max_actions_per_hour", 6)):
        return False, "лимит: слишком много действий за час"
    if int(state.get("consecutive_failures", 0)) >= int(lim.get("max_consecutive_failures", 2)):
        return False, "лимит: неудачи подряд -- страж зажался, нужен ручной разбор и arm"
    if free_gb() < float(lim.get("min_free_gb", 10)):
        return False, "лимит: на диске меньше минимума"
    return True, ""


def disarm(policy, reason, detail="", incident=True):
    policy["arm"] = False
    policy["_disarmed_reason"] = reason
    policy["_disarmed_ts"] = NOW_ISO
    save_policy(policy)
    if incident:
        text = "\n".join([
            "# Инцидент самолечения",
            "",
            "Время: %s" % NOW_ISO,
            "Причина зажатия стража: %s" % reason,
            "Подробность: %s" % (detail or "-"),
            "",
            "Страж вернулся в строгий режим (arm=false). Дальше руками:",
            "  1) посмотреть последние C:\\Marfa\\logs\\heal_*.log",
            "  2) python marfa_selfheal.py check",
            "  3) починить причину",
            "  4) python marfa_selfheal.py arm",
            "",
            "Журнал одной строкой: C:\\Marfa\\logs\\heal_report.log",
        ])
        INCIDENT_PATH.write_text(text, encoding="utf-8")
    report("страж зажат: %s%s" % (reason, (" -- подробности: %s" % INCIDENT_PATH.name) if incident else ""))


# --------------------------------------------------------------------------
# песочница
# --------------------------------------------------------------------------

_ENV_KEEP = {
    "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "PATHEXT", "OS",
    "NUMBEROFPROCESSORS", "PROCESSOR_ARCHITECTURE", "COMPUTERNAME",
    "USERNAME", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
    "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "LANG",
}


class SandboxRefusal(Exception):
    pass


def sandbox_env(policy):
    env = {}
    for k, v in os.environ.items():
        if k.upper() in _ENV_KEEP:
            env[k] = v
    for k in policy.get("sandbox", {}).get("env_keep", []):
        if k in os.environ:
            env[k] = os.environ[k]
    paths = [r"C:\Windows\System32", r"C:\Windows", str(ROOT)] if IS_WIN else ["/usr/bin", "/bin", str(ROOT)]
    for p in policy.get("sandbox", {}).get("extra_path", []):
        if p:
            paths.append(str(p))
    py_dir = os.path.dirname(sys.executable)
    if py_dir:
        paths.append(py_dir)
    env["PATH"] = os.pathsep.join(paths)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def assert_allowed_exe(policy, argv, extra=()):
    if not argv:
        raise SandboxRefusal("пустая команда")
    exe = os.path.basename(str(argv[0])).lower()
    allowed = set(a.lower() for a in policy.get("sandbox", {}).get("allowed_executables", []))
    allowed |= set(a.lower() for a in extra)
    if exe in allowed:
        return
    if IS_WIN and (exe + ".exe") in allowed:
        return
    if exe.startswith("python") and "python.exe" in allowed:
        return
    raise SandboxRefusal("песочница отказала: '%s' не в белом списке исполнимых" % exe)


def sandbox_run(policy, argv, cwd=None, timeout=None, log_name="action", extra=()):
    """Короткое действие: подождать до конца, вывод -- в лог. Возвращает (rc, log)."""
    assert_allowed_exe(policy, argv, extra)
    LOGS.mkdir(parents=True, exist_ok=True)
    log_path = LOGS / ("heal_%s_%s.log" % (TS, log_name))
    to = int(timeout or policy.get("sandbox", {}).get("action_timeout_sec", 900))
    with open(log_path, "w", encoding="utf-8", errors="replace") as fh:
        fh.write("CMD: %s\nCWD: %s\nTIMEOUT: %s\n---\n" % (" ".join(map(str, argv)), cwd or ROOT, to))
        fh.flush()
        try:
            p = subprocess.run(list(map(str, argv)), cwd=str(cwd or ROOT),
                               env=sandbox_env(policy), stdout=fh, stderr=subprocess.STDOUT,
                               stdin=subprocess.DEVNULL, timeout=to, shell=False)
            return p.returncode, str(log_path)
        except subprocess.TimeoutExpired:
            fh.write("\n[песочница: таймаут %s c]\n" % to)
            return "TIMEOUT", str(log_path)
        except FileNotFoundError as e:
            fh.write("\n[песочница: не найдено %r]\n" % (e,))
            return "NOTFOUND", str(log_path)


def sandbox_capture(policy, argv, timeout=60, log_name="probe", extra=()):
    """Запрос (netstat, проверка import): вернуть (rc, stdout)."""
    assert_allowed_exe(policy, argv, extra)
    to = int(timeout)
    try:
        p = subprocess.run(list(map(str, argv)), cwd=str(ROOT), env=sandbox_env(policy),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL, timeout=to, shell=False)
        out = p.stdout.decode("utf-8", "replace")
        if p.returncode != 0:
            LOGS.mkdir(parents=True, exist_ok=True)
            lp = LOGS / ("heal_%s_%s.log" % (TS, log_name))
            with open(lp, "w", encoding="utf-8", errors="replace") as fh:
                fh.write("CMD: %s\nRC: %s\n---\n%s" % (" ".join(map(str, argv)), p.returncode, out))
        return p.returncode, out
    except subprocess.TimeoutExpired as e:
        raw = e.stdout or b""
        return "TIMEOUT", raw.decode("utf-8", "replace") + ("\n[таймаут %s c]" % to)
    except FileNotFoundError as e:
        return "NOTFOUND", repr(e)


def start_detached(policy, argv, name, extra=()):
    """Запуск долгого сервиса (мозг/панель): не ждать, писать вывод в лог."""
    assert_allowed_exe(policy, argv, extra)
    LOGS.mkdir(parents=True, exist_ok=True)
    log_path = LOGS / ("heal_%s_%s.log" % (TS, name))
    fh = open(log_path, "w", encoding="utf-8", errors="replace")
    fh.write("START: %s\nCWD: %s\n---\n" % (" ".join(map(str, argv)), ROOT))
    fh.flush()
    subprocess.Popen(list(map(str, argv)), cwd=str(ROOT), env=sandbox_env(policy),
                    stdout=fh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                    creationflags=DETACHED_FLAGS, close_fds=False)
    return log_path


# --------------------------------------------------------------------------
# health-проверки
# --------------------------------------------------------------------------

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_get(url, timeout=8):
    if not url:
        return False, "нет адреса", ""
    try:
        with _OPENER.open(url, timeout=timeout) as r:
            body = r.read(512).decode("utf-8", "replace").strip()
            return (r.status == 200), "HTTP %s" % r.status, body
    except Exception as e:
        return False, ("%s: %s" % (type(e).__name__, str(e)))[:160], ""


def wait_for(url, patience_sec, interval=5, timeout=10):
    start = time.time()
    deadline = start + int(patience_sec)
    last = ""
    while time.time() < deadline:
        ok, msg, _ = http_get(url, timeout=timeout)
        if ok:
            return True, msg, int(time.time() - start)
        last = msg
        time.sleep(interval)
    return False, last, int(time.time() - start)


def service_check(policy, name):
    svc = policy.get("services", {}).get(name, {})
    if not svc.get("enabled", name == "brain"):
        return {"ok": None, "detail": "выключена в политике"}
    url = svc.get("health_url", "")
    if name == "brain" and not url:
        url = brain_health_url(policy)
    if not url:
        return {"ok": None, "detail": "не настроен health-url"}
    ok, msg, _ = http_get(url, timeout=8)
    return {"ok": ok, "detail": msg}


def quick_check(policy):
    return dict((name, service_check(policy, name)) for name in ("brain", "panel", "eyes"))


def regressions(pre, post):
    out = []
    for name, v in pre.items():
        if v.get("ok") is True and post.get(name, {}).get("ok") is not True:
            out.append(name)
    return out


# --------------------------------------------------------------------------
# разбор команды мозга
# --------------------------------------------------------------------------

def split_cmd(s):
    argv, cur, in_q = [], [], False
    for ch in s:
        if ch == '"':
            in_q = not in_q
        elif ch.isspace() and not in_q:
            if cur:
                argv.append("".join(cur))
                cur = []
        else:
            cur.append(ch)
    if cur:
        argv.append("".join(cur))
    return argv


def iter_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            for s in iter_strings(v):
                yield s
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            for s in iter_strings(v):
                yield s


def _find_llama_argv(obj):
    """Если команда хранится списком -- вернуть этот список."""
    if isinstance(obj, (list, tuple)):
        strs = [x for x in obj if isinstance(x, str)]
        if strs and any("llama-server" in x.lower() for x in strs):
            return [x for x in obj if isinstance(x, (str, int))]
        for v in obj:
            r = _find_llama_argv(v)
            if r:
                return r
    elif isinstance(obj, dict):
        for v in obj.values():
            r = _find_llama_argv(v)
            if r:
                return r
    return None


def brain_command(policy):
    svc = policy.get("services", {}).get("brain", {})
    src = ROOT / svc.get("command_from", "start_marfa.json")
    if not src.exists():
        return None, "не найден %s" % src
    try:
        with open(src, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
    except Exception as e:
        return None, "%s не читается как JSON: %r" % (src.name, e)
    argv = _find_llama_argv(data)
    if argv:
        return [str(x) for x in argv], None
    for s in iter_strings(data):
        if "llama-server" in s.lower():
            cand = split_cmd(s)
            if len(cand) >= 2 and any(
                a.lower().endswith(".gguf") or a in ("--model", "-m") for a in cand
            ):
                return cand, None
    for s in iter_strings(data):
        if "llama-server" in s.lower() and len(s) > len("llama-server"):
            return split_cmd(s), None
    return None, "в %s не найдена команда llama-server" % src.name


def argv_value(argv, flag):
    for i, a in enumerate(argv):
        if a == flag and i + 1 < len(argv):
            return argv[i + 1]
    return None


def resolve_maybe(path):
    p = Path(path or "")
    if not p.is_absolute():
        p = ROOT / p
    return p


def brain_info(argv):
    model = None
    for a in argv[1:]:
        if a.lower().endswith(".gguf"):
            model = a
            break
    m = argv_value(argv, "--model") or argv_value(argv, "-m")
    if m:
        model = m
    port = argv_value(argv, "--port") or argv_value(argv, "-port") or argv_value(argv, "-p")
    try:
        port = int(port) if port else None
    except ValueError:
        port = None
    ngl = argv_value(argv, "-ngl") or argv_value(argv, "--n-gpu-layers") or argv_value(argv, "--ngl")
    try:
        ngl = int(ngl) if ngl is not None else None
    except ValueError:
        ngl = None
    exe = argv[0]
    if not Path(exe).is_file():
        w = shutil.which("llama-server.exe" if IS_WIN else "llama-server")
        if w:
            exe = w
    return {"model": model, "port": port or 8080, "ngl": ngl, "exe": exe, "argv": argv}


def brain_health_url(policy, info=None):
    url = policy.get("services", {}).get("brain", {}).get("health_url")
    if url:
        return url
    if info is None:
        argv, err = brain_command(policy)
        if err:
            return ""
        info = brain_info(argv)
    return "http://127.0.0.1:%d/health" % info["port"]


def url_port(url):
    m = re.search(r":(\d+)(?:/|$|\?)", url or "")
    return int(m.group(1)) if m else None


def read_log_tail(log_path, n=8):
    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        return " | ".join(lines[-n:])[-400:]
    except Exception:
        return ""


# --------------------------------------------------------------------------
# останов процессов
# --------------------------------------------------------------------------

def kill_image(policy, image):
    try:
        rc, log = sandbox_run(policy, ["taskkill", "/IM", image, "/F"],
                              timeout=30, log_name="kill")
        return rc, log
    except SandboxRefusal as e:
        return "REFUSED", str(e)


def kill_port(policy, port):
    try:
        rc, out = sandbox_capture(policy, ["netstat", "-ano"], timeout=30, log_name="netstat")
    except SandboxRefusal:
        return []
    if rc != 0:
        return []
    pids = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[3].upper() == "LISTENING" and parts[1].endswith(":%d" % int(port)):
            pid = parts[4]
            if pid.isdigit() and int(pid) > 4:
                pids.add(pid)
    for pid in sorted(pids):
        try:
            sandbox_run(policy, ["taskkill", "/F", "/PID", pid],
                        timeout=30, log_name="kill_pid")
        except SandboxRefusal:
            pass
    return sorted(pids)


# --------------------------------------------------------------------------
# бэкап и откат
# --------------------------------------------------------------------------

def backup_files(paths, scenario):
    BACKUP.mkdir(parents=True, exist_ok=True)
    bdir = BACKUP / ("heal_%s_%s" % (TS, scenario))
    bdir.mkdir(parents=True, exist_ok=True)
    entries = []
    for i, p in enumerate(paths):
        p = Path(p)
        rel = p.name if len(paths) == 1 else "%02d_%s" % (i, p.name)
        dst = bdir / rel
        shutil.copy2(str(p), str(dst))
        entries.append({"file": str(p), "backup": str(dst)})
    manifest = {"scenario": scenario, "type": "files", "created": NOW_ISO, "files": entries}
    (bdir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return bdir


def rollback_pip(policy, manifest):
    py = policy.get("venv_python") or ""
    freeze = None
    for e in manifest.get("files", []):
        if e.get("file", "").startswith("pip:"):
            freeze = e.get("backup")
    if not (freeze and Path(freeze).exists() and py and Path(py).exists()):
        return False, "не могу откатить pip-пакеты (нет снапшота или venv)"
    try:
        rc, log = sandbox_run(policy, [py, "-m", "pip", "install", "-r", freeze],
                              timeout=900, log_name="pip_rollback")
    except SandboxRefusal as e:
        return False, "песочница отказала: %s" % e
    return (rc == 0), "pip install -r freeze -> %s (лог: %s)" % ("OK" if rc == 0 else rc, log)


def perform_rollback(policy, bdir):
    bdir = Path(bdir)
    mpath = bdir / "manifest.json"
    if not mpath.exists():
        return False, "в %s нет manifest.json -- откатывать нечего" % bdir
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8-sig"))
    except Exception as e:
        return False, "manifest.json не читается: %r" % e
    if manifest.get("type") == "pip_freeze":
        return rollback_pip(policy, manifest)
    restored, errors = [], []
    after = bdir / "after_state"
    for e in manifest.get("files", []):
        src = Path(e.get("backup", ""))
        dst = Path(e.get("file", ""))
        if not src.exists():
            errors.append("нет бэкапа %s" % src)
            continue
        try:
            if dst.exists():
                after.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(dst), str(after / dst.name))
            shutil.copy2(str(src), str(dst))
            restored.append(dst.name or "?")
        except Exception as ex:
            errors.append("%s: %r" % (dst.name or "?", ex))
    detail = "восстановлено: %s" % (", ".join(restored) if restored else "ничего")
    if errors:
        detail += " | ошибки: %s" % "; ".join(errors)
    return (not errors), detail


# --------------------------------------------------------------------------
# сценарии белого списка
# --------------------------------------------------------------------------

def restart_brain_core(policy, extra_note=""):
    argv, err = brain_command(policy)
    if err:
        return {"ok": False, "backup_dir": "", "touched": ["brain"], "detail": err}
    info = brain_info(argv)
    argv[0] = info["exe"]
    kill_image(policy, "llama-server.exe")
    if info["port"]:
        kill_port(policy, info["port"])
    time.sleep(3)
    try:
        log = start_detached(policy, argv, "brain")
    except (SandboxRefusal, OSError) as e:
        return {"ok": False, "backup_dir": "", "touched": ["brain"],
                "detail": "не смогла запустить мозг: %r" % (e,)}
    url = brain_health_url(policy, info)
    if not url:
        return {"ok": False, "backup_dir": "", "touched": ["brain"],
                "detail": "не смогла определить адрес здоровья мозга"}
    patience = policy.get("services", {}).get("brain", {}).get("patience_sec", 600)
    ok, msg, secs = wait_for(url, patience)
    if ok:
        return {"ok": True, "backup_dir": "", "touched": ["brain"],
                "detail": "мозг поднялся и ответил за %s c %s" % (secs, extra_note).strip()}
    return {"ok": False, "backup_dir": "", "touched": ["brain"],
            "detail": "мозг не ответил за %s c (%s); лог: %s; хвост: %s"
                      % (patience, msg, log, read_log_tail(log))}


def resolve_launcher(policy, launcher):
    p = Path(launcher)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        return None, "запускатель не найден: %s" % p
    suf = p.suffix.lower()
    if suf in (".bat", ".cmd"):
        return ["cmd", "/c", str(p)], None
    if suf == ".ps1":
        return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(p)], None
    if suf == ".py":
        py = policy.get("venv_python") or sys.executable
        if not (py and Path(py).exists()):
            py = sys.executable
        return [py, str(p)], None
    return None, "не знаю, как запускать %s" % p.name


def restart_service(policy, name):
    svc = policy.get("services", {}).get(name, {})
    launcher = svc.get("launcher", "")
    if not svc.get("enabled") or not launcher:
        cands = svc.get("candidates") or []
        hint = ("кандидаты: %s" % "; ".join(cands)) if cands else "запусти init"
        return {"ok": False, "backup_dir": "", "touched": [name],
                "detail": "страж ещё не подтвердил запускатель для %s -- %s" % (name, hint)}
    argv, err = resolve_launcher(policy, launcher)
    if err:
        return {"ok": False, "backup_dir": "", "touched": [name], "detail": err}
    url = svc.get("health_url", "")
    port = url_port(url)
    if port:
        kill_port(policy, port)
    time.sleep(2)
    try:
        log = start_detached(policy, argv, name, extra=("cmd.exe", "powershell.exe"))
    except (SandboxRefusal, OSError) as e:
        return {"ok": False, "backup_dir": "", "touched": [name],
                "detail": "не смогла запустить %s: %r" % (name, e)}
    ok, msg, secs = wait_for(url, svc.get("patience_sec", 90))
    if ok:
        return {"ok": True, "backup_dir": "", "touched": [name],
                "detail": "%s поднялся и ответил за %s c" % (name, secs)}
    return {"ok": False, "backup_dir": "", "touched": [name],
            "detail": "%s не ответил (%s); лог: %s; хвост: %s"
                      % (name, msg, log, read_log_tail(log))}


def scn_restart_brain(policy):
    return restart_brain_core(policy)


def scn_restart_panel(policy):
    return restart_service(policy, "panel")


def scn_restart_eyes(policy):
    return restart_service(policy, "eyes")


def choose_model(policy, exclude_name=None):
    if not MODELS.exists():
        return None
    for name in policy.get("model_preference", []):
        p = MODELS / name
        if p.exists() and (not exclude_name or p.name != exclude_name):
            return p
    best = None
    for p in MODELS.glob("*.gguf"):
        if exclude_name and p.name == exclude_name:
            continue
        try:
            size = p.stat().st_size
        except OSError:
            continue
        if best is None or size > best[1]:
            best = (p, size)
    return best[0] if best else None


def config_files_containing(needle):
    own = Path(__file__).resolve()
    skip = {own, POLICY_PATH.resolve(), STATE_PATH.resolve()}
    targets = []
    for p in sorted(ROOT.iterdir()):
        try:
            if p.is_dir() or p in skip:
                continue
            if p.suffix.lower() not in (".json", ".bat", ".cmd", ".ps1", ".py", ".txt"):
                continue
            if p.stat().st_size > 1000000:
                continue
            data = p.read_bytes()
        except OSError:
            continue
        if needle in data:
            targets.append(p)
    return targets


def apply_model_patch(policy, old_name, new_name, scenario_tag="patch_model"):
    """Бэкап -> замена имени модели в конфигах -> проверка JSON. При невалидном JSON -- откат."""
    old_b = old_name.encode("utf-8")
    new_b = new_name.encode("utf-8")
    targets = config_files_containing(old_b)
    if not targets:
        return None, [], "имя '%s' не найдено ни в одном конфиге C:\\Marfa" % old_name
    bdir = backup_files(targets, scenario_tag)
    changed = []
    for p in targets:
        data = p.read_bytes()
        new_data = data.replace(old_b, new_b)
        if p.suffix.lower() == ".json":
            try:
                json.loads(new_data.decode("utf-8"))
            except Exception as e:
                perform_rollback(policy, bdir)
                return bdir, changed, "%s после замены перестал быть валидным JSON (%r) -- откат" % (p.name, e)
        p.write_bytes(new_data)
        changed.append(p.name)
    return bdir, changed, None


def scn_patch_model_path(policy):
    argv, err = brain_command(policy)
    if err:
        return {"ok": False, "backup_dir": "", "touched": ["brain"], "detail": err}
    info = brain_info(argv)
    old = info.get("model")
    if not old:
        return {"ok": False, "backup_dir": "", "touched": ["brain"],
                "detail": "в команде мозга не найден .gguf"}
    old_path = resolve_maybe(old)
    if old_path.exists():
        url = brain_health_url(policy, info)
        ok, msg, _ = http_get(url, timeout=8) if url else (False, "нет url", "")
        if ok:
            return {"ok": True, "backup_dir": "", "touched": ["brain"],
                    "detail": "модель на месте (%s), мозг отвечает -- чинить нечего" % old_path.name}
        return {"ok": False, "backup_dir": "", "touched": ["brain"],
                "detail": "файл модели на месте, но мозг не отвечает (%s) -- нужен restart_brain" % msg}
    new = choose_model(policy, exclude_name=old_path.name)
    if not new:
        return {"ok": False, "backup_dir": "", "touched": ["brain"],
                "detail": "в C:\\Marfa\\models нет ни одного .gguf"}
    bdir, changed, perr = apply_model_patch(policy, old_path.name, new.name)
    if perr:
        return {"ok": False, "backup_dir": str(bdir) if bdir else "", "touched": ["brain"], "detail": perr}
    res = restart_brain_core(policy, extra_note="(модель: %s)" % new.name)
    res["backup_dir"] = str(bdir)
    res["patched_files"] = changed
    return res


def _patch_ngl(policy, new_ngl):
    svc = policy.get("services", {}).get("brain", {})
    src = ROOT / svc.get("command_from", "start_marfa.json")
    if not src.exists():
        return None, [], "нет %s" % src.name
    data = src.read_bytes()
    new_data, n = re.subn(rb"-ngl[ \t]+(\d+)", ("-ngl %d" % new_ngl).encode("utf-8"), data)
    if n == 0:
        return None, [], "в %s не найден флаг -ngl" % src.name
    bdir = backup_files([src], "reduce_ngl")
    try:
        json.loads(new_data.decode("utf-8"))
    except Exception as e:
        perform_rollback(policy, bdir)
        return bdir, [], "%s после правки -ngl не валиден (%r) -- откат" % (src.name, e)
    src.write_bytes(new_data)
    return bdir, [src.name], None


def discover_venv():
    for cand in (ROOT / "venv" / "Scripts" / "python.exe",
                 ROOT / ".venv" / "Scripts" / "python.exe",
                 ROOT / "panel" / "venv" / "Scripts" / "python.exe",
                 ROOT / "eyes" / "venv" / "Scripts" / "python.exe"):
        if cand.exists():
            return str(cand)
    for cfg in ROOT.glob("*/pyvenv.cfg"):
        py = cfg.parent / "Scripts" / "python.exe"
        if py.exists():
            return str(py)
    return ""


def scn_brain_oom_fallback(policy):
    argv, err = brain_command(policy)
    if err:
        return {"ok": False, "backup_dir": "", "touched": ["brain"], "detail": err}
    info = brain_info(argv)
    url = brain_health_url(policy, info)
    ok, msg, _ = http_get(url, timeout=8) if url else (False, "", "")
    if ok:
        return {"ok": True, "backup_dir": "", "touched": ["brain"],
                "detail": "мозг уже жив -- план Б не нужен"}
    tried = []
    first_bdir = ""
    for step in policy.get("oom_plan", []):
        if step == "switch_model":
            cur = (info.get("model") and Path(info["model"]).name) or None
            if not cur:
                tried.append("switch_model: в команде нет имени модели")
                continue
            new = choose_model(policy, exclude_name=cur)
            if not new:
                tried.append("switch_model: нет другой модели в C:\\Marfa\\models")
                continue
            bdir, changed, perr = apply_model_patch(policy, cur, new.name, scenario_tag="oom_switch")
            if perr:
                tried.append("switch_model: %s" % perr)
                continue
            if not first_bdir:
                first_bdir = str(bdir)
            res = restart_brain_core(policy, extra_note="(план Б: модель %s)" % new.name)
            res["backup_dir"] = str(bdir)
            if res["ok"]:
                return res
            tried.append("switch_model на %s: %s" % (new.name, res["detail"]))
            continue
        m = re.match(r"^reduce_ngl_(\d+)$", str(step))
        if m:
            bdir, changed, perr = _patch_ngl(policy, int(m.group(1)))
            if perr:
                tried.append("reduce_ngl: %s" % perr)
                continue
            if not first_bdir:
                first_bdir = str(bdir)
            res = restart_brain_core(policy, extra_note="(план Б: -ngl %s)" % m.group(1))
            res["backup_dir"] = str(bdir)
            if res["ok"]:
                return res
            tried.append("reduce_ngl_%s: %s" % (m.group(1), res["detail"]))
            continue
        tried.append("неизвестный шаг плана: %s" % step)
    return {"ok": False, "backup_dir": first_bdir, "touched": ["brain"],
            "detail": "план Б исчерпан: %s" % " ; ".join(tried)}


def scn_pip_install_missing(policy):
    py = policy.get("venv_python") or discover_venv()
    if not (py and Path(py).exists()):
        return {"ok": False, "backup_dir": "", "touched": [],
                "detail": "не найден python виртуального окружения; впиши venv_python в heal_policy.json"}
    missing = []
    for m in policy.get("required_modules", []):
        rc, out = sandbox_capture(policy, [py, "-c", "import %s" % m],
                                   timeout=240, log_name="probe_mod")
        if rc != 0:
            missing.append(m)
    if not missing:
        return {"ok": True, "backup_dir": "", "touched": [],
                "detail": "все модули (%s) уже на месте"
                          % ", ".join(policy.get("required_modules", []))}
    BACKUP.mkdir(parents=True, exist_ok=True)
    bdir = BACKUP / ("heal_%s_pip" % TS)
    bdir.mkdir(parents=True, exist_ok=True)
    rc, out = sandbox_capture(policy, [py, "-m", "pip", "freeze"], timeout=300, log_name="pip_freeze")
    freeze = bdir / "freeze_before.txt"
    freeze.write_text(out or "", encoding="utf-8")
    manifest = {"scenario": "pip_install_missing", "type": "pip_freeze",
                "created": NOW_ISO, "missing": missing,
                "files": [{"file": "pip:venv", "backup": str(freeze)}]}
    (bdir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    rc, log = sandbox_run(policy, [py, "-m", "pip", "install"] + missing,
                          timeout=900, log_name="pip_install")
    if rc != 0:
        return {"ok": False, "backup_dir": str(bdir), "touched": [],
                "detail": "pip install не прошёл (rc=%s); лог: %s" % (rc, log)}
    details = ["установлено: %s" % ", ".join(missing)]
    touched = []
    all_ok = True
    for name in ("panel", "eyes"):
        svc = policy.get("services", {}).get(name, {})
        if svc.get("enabled") and svc.get("launcher"):
            r = restart_service(policy, name)
            details.append("%s: %s" % (name, r["detail"]))
            touched.append(name)
            if not r["ok"]:
                all_ok = False
    return {"ok": all_ok, "backup_dir": str(bdir), "touched": touched,
            "detail": " ; ".join(details)}


SCENARIOS = {
    "restart_brain": scn_restart_brain,
    "restart_panel": scn_restart_panel,
    "restart_eyes": scn_restart_eyes,
    "patch_model_path": scn_patch_model_path,
    "pip_install_missing": scn_pip_install_missing,
    "brain_oom_fallback": scn_brain_oom_fallback,
}


# --------------------------------------------------------------------------
# запуск сценария со всеми гарантиями
# --------------------------------------------------------------------------

def run_fix(policy, state, scenario, via="fix"):
    allowed, reason = guard_allows(policy, state, scenario)
    if not allowed:
        report("%s %s: страж не пропустил -- %s" % (via, scenario, reason))
        return False
    print("-- сценарий: %s" % scenario)
    pre = quick_check(policy)
    try:
        res = SCENARIOS[scenario](policy)
    except SandboxRefusal as e:
        res = {"ok": False, "backup_dir": "", "touched": [], "detail": "песочница отказала: %s" % e}
    except Exception as e:
        res = {"ok": False, "backup_dir": "", "touched": [], "detail": "сбой: %r" % (e,)}
    post = quick_check(policy)
    regs = regressions(pre, post)
    success = bool(res.get("ok")) and not regs
    bdir = res.get("backup_dir") or ""
    if success:
        record_action(state, scenario, "OK", res.get("detail", ""))
        report("%s %s: OK -- %s" % (via, scenario, res.get("detail", "")))
        return True
    # провал: откат, перезапуск затронутых, повторная проверка
    rb_ok, rb_info = (not bdir), "откатывать нечего"
    if bdir:
        rb_ok, rb_info = perform_rollback(policy, bdir)
        for name in res.get("touched", []):
            if name == "brain":
                restart_brain_core(policy, extra_note="(проверка после отката)")
            else:
                svc = policy.get("services", {}).get(name, {})
                if svc.get("enabled") and svc.get("launcher"):
                    restart_service(policy, name)
        post2 = quick_check(policy)
        regs2 = regressions(pre, post2)
        rb_ok = rb_ok and not regs2
        rb_info += " ; после отката регрессий: %s" % (", ".join(regs2) if regs2 else "нет")
    if regs and res.get("ok"):
        head = "FAIL (задел соседей: %s): %s" % (", ".join(regs), res.get("detail", ""))
    else:
        head = "FAIL: %s" % res.get("detail", "")
    if rb_ok:
        detail = "%s | откат: %s -- дом в исходном состоянии" % (head, rb_info)
    else:
        detail = "%s | ОТКАТ НЕ УДАЛСЯ: %s" % (head, rb_info)
    record_action(state, scenario, "FAIL", detail)
    report("%s %s: %s" % (via, scenario, detail))
    if not rb_ok:
        disarm(policy, "откат после неудачи '%s' не удался" % scenario, detail)
    else:
        lim = int(policy.get("limits", {}).get("max_consecutive_failures", 2))
        if int(state.get("consecutive_failures", 0)) >= lim:
            disarm(policy, "подряд %s неудачи самолечения" % state.get("consecutive_failures"), detail)
    return False


# --------------------------------------------------------------------------
# режимы
# --------------------------------------------------------------------------

def cmd_test(policy, state):
    print("=" * 60)
    print("САМОТЕСТ (дом не трогает)")
    print("=" * 60)
    ok_all = True
    rc, out = sandbox_capture(policy, [sys.executable, "-c", "print('ping')"],
                              timeout=30, log_name="selftest_allow")
    t1 = (rc == 0 and "ping" in out)
    print("1. песочница пускает разрешённое: %s" % ("ПРОЙДЕН" if t1 else "ПРОВАЛ"))
    ok_all = ok_all and t1
    refused = False
    try:
        sandbox_capture(policy, [str(ROOT / "definitely_forbidden_xyz.exe"), "--x"],
                        timeout=10, log_name="selftest_deny")
    except SandboxRefusal:
        refused = True
    t2 = refused
    print("2. песочница отказывает чужому exe: %s" % ("ПРОЙДЕН" if t2 else "ПРОВАЛ"))
    ok_all = ok_all and t2
    BACKUP.mkdir(parents=True, exist_ok=True)
    scratch = BACKUP / ("heal_%s_test" % TS)
    scratch.mkdir(parents=True, exist_ok=True)
    probe = scratch / "probe.txt"
    probe.write_text("исходная версия", encoding="utf-8")
    bdir = backup_files([probe], "selftest")
    probe.write_text("сломанная версия", encoding="utf-8")
    rb_ok, rb_detail = perform_rollback(policy, bdir)
    content = probe.read_text(encoding="utf-8")
    t3 = (rb_ok and content == "исходная версия")
    print("3. бэкап и откат: %s (%s)" % ("ПРОЙДЕН" if t3 else "ПРОВАЛ", rb_detail))
    ok_all = ok_all and t3
    shutil.rmtree(scratch, ignore_errors=True)
    shutil.rmtree(bdir, ignore_errors=True)
    t4 = split_cmd('"C:\\llama\\llama-server.exe" -m "C:\\Marfa\\models\\big model.gguf" --port 5001 -ngl 90') == [
        "C:\\llama\\llama-server.exe", "-m", "C:\\Marfa\\models\\big model.gguf",
        "--port", "5001", "-ngl", "90"]
    print("4. парсер команды с кавычками: %s" % ("ПРОЙДЕН" if t4 else "ПРОВАЛ"))
    ok_all = ok_all and t4
    qc = quick_check(policy)
    for name in ("brain", "panel", "eyes"):
        v = qc.get(name) or {}
        if v.get("ok") is True:
            print("5. %s: сейчас отвечает (%s)" % (name, v.get("detail")))
        elif v.get("ok") is False:
            print("5. %s: сейчас НЕ отвечает (%s)" % (name, v.get("detail")))
        else:
            print("5. %s: не настроен/выключен -- не проверяю" % name)
    print("-" * 60)
    print("ИТОГ САМОТЕСТА: %s" % ("ВСЁ ПРОЙДЕНО -- можно init и arm" if ok_all else "ЕСТЬ ПРОВАЛЫ -- см. выше"))
    return ok_all


def find_candidates(markers):
    cands = []
    dirs = [ROOT]
    for sub in ("panel", "eyes"):
        d = ROOT / sub
        if d.is_dir():
            dirs.append(d)
    for d in dirs:
        for p in sorted(d.iterdir()):
            try:
                if not p.is_file() or p.suffix.lower() not in (".bat", ".cmd", ".ps1", ".py"):
                    continue
                if p.name == Path(__file__).name:
                    continue
                txt = p.read_text(encoding="utf-8", errors="replace").lower()
            except OSError:
                continue
            if any(mk in txt for mk in markers):
                cands.append(str(p.relative_to(ROOT)))
    return cands


def cmd_init(policy, state):
    print("=" * 60)
    print("INIT: ищу запускатели и настраиваю черновик политики")
    print("=" * 60)
    existed = POLICY_PATH.exists()
    argv, err = brain_command(policy)
    if err:
        print("мозг: %s" % err)
    else:
        info = brain_info(argv)
        url = "http://127.0.0.1:%d/health" % info["port"]
        policy["services"]["brain"]["health_url"] = url
        policy["services"]["brain"]["enabled"] = True
        print("мозг: команда найдена; здоровье = %s" % url)
        exe_dir = os.path.dirname(str(resolve_maybe(info["exe"])))
        if exe_dir and exe_dir not in policy["sandbox"]["extra_path"]:
            policy["sandbox"]["extra_path"].append(exe_dir)
            print("      песочница: в PATH добавлена папка llama-server: %s" % exe_dir)
    py = policy.get("venv_python") or discover_venv()
    if py:
        policy["venv_python"] = py
        print("venv: %s" % py)
    else:
        print("venv: не найден -- впиши путь к python окружения в venv_python")
    for name, markers in (("panel", ["5001", "flask", "panel"]), ("eyes", ["8083", "eyes"])):
        cands = find_candidates(markers)
        policy["services"][name]["candidates"] = cands
        if cands:
            print("%s: кандидаты на запускатель -- %s" % (name, "; ".join(cands)))
        else:
            print("%s: кандидатов не нашлось -- впиши launcher вручную" % name)
    save_policy(policy)
    print("")
    if not existed:
        print("Создан черновик %s." % POLICY_PATH.name)
    print("Дальше:")
    print("  1) в heal_policy.json у panel/eyes выбери правильный candidate,")
    print("     впиши его в launcher и постав enabled=true (мозг уже включён)")
    print("  2) python marfa_selfheal.py test   -- самотест (безопасно)")
    print("  3) python marfa_selfheal.py arm    -- ослабить стража")
    print("  4) python marfa_selfheal.py check  -- диагностика дома")


def cmd_check(policy, state):
    print("=" * 60)
    print("ДИАГНОСТИКА ДОМА (только чтение)")
    print("=" * 60)
    argv, err = brain_command(policy)
    if err:
        print("мозг: команда не читается -- %s" % err)
    else:
        info = brain_info(argv)
        print("мозг: exe=%s" % info["exe"])
        print("      модель=%s" % (info["model"] or "?"))
        if info["model"]:
            mp = resolve_maybe(info["model"])
            if mp.exists():
                print("      файл модели: НАЙДЕН, %.1f ГБ" % (mp.stat().st_size / 1000 ** 3))
            else:
                print("      файл модели: ОТСУТСТВУЕТ -- сценарий patch_model_path")
        print("      порт=%s, ngl=%s" % (info["port"], info["ngl"]))
        url = brain_health_url(policy, info)
        ok, msg, _ = http_get(url, timeout=8) if url else (False, "нет url", "")
        print("      здоровье (%s): %s" % (url or "?", "ЖИВ" if ok else "не отвечает (%s)" % msg))
    qc = quick_check(policy)
    for name in ("panel", "eyes"):
        v = qc.get(name) or {}
        if v.get("ok") is True:
            print("%s: ЖИВ (%s)" % (name, v.get("detail")))
        elif v.get("ok") is False:
            print("%s: НЕ ОТВЕЧАЕТ (%s)" % (name, v.get("detail")))
        else:
            print("%s: не проверяется (выключено/не настроено)" % name)
    py = policy.get("venv_python") or discover_venv()
    if py and Path(py).exists():
        missing = []
        for m in policy.get("required_modules", []):
            rc, out = sandbox_capture(policy, [py, "-c", "import %s" % m],
                                       timeout=240, log_name="probe_mod")
            if rc != 0:
                missing.append(m)
        print("venv: %s" % py)
        print("      модули: %s" % (", ".join(missing) if missing else "все на месте"))
    else:
        print("venv: не найден -- впиши venv_python в heal_policy.json")
    lim = policy.get("limits", {})
    print("диск: %.1f ГБ свободно (минимум стража: %s ГБ)" % (free_gb(), lim.get("min_free_gb", 10)))
    print("страж: %s | действий за час: %s/%s | неудач подряд: %s/%s" % (
        "ослаблен (arm=true)" if policy.get("arm") else "строгий (arm=false)",
        actions_last_hour(state), lim.get("max_actions_per_hour", 6),
        state.get("consecutive_failures", 0), lim.get("max_consecutive_failures", 2)))
    print("-" * 60)
    print("подсказки: fix restart_brain / patch_model_path / brain_oom_fallback;")
    print("           самолечение включается: python marfa_selfheal.py arm")


def cmd_status(policy, state):
    lim = policy.get("limits", {})
    print("страж: %s" % ("ослаблен (arm=true)" if policy.get("arm") else "строгий (arm=false)"))
    if not policy.get("arm") and policy.get("_disarmed_reason"):
        print("  зажат: %s (%s)" % (policy["_disarmed_reason"], policy.get("_disarmed_ts", "")))
    print("лимиты: действий/час=%s, неудач подряд=%s, мин. диск=%s ГБ" % (
        lim.get("max_actions_per_hour", 6), lim.get("max_consecutive_failures", 2),
        lim.get("min_free_gb", 10)))
    print("действий за последний час: %s" % actions_last_hour(state))
    print("неудач подряд: %s" % state.get("consecutive_failures", 0))
    acts = state.get("actions", [])[-10:]
    if acts:
        print("последние действия:")
        for a in reversed(acts):
            print("  %s %s %s -- %s" % (a.get("ts"), a.get("result"), a.get("scenario"),
                                        (a.get("detail") or "")[:110]))
    else:
        print("действий ещё не было")
    if REPORT_PATH.exists():
        print("хвост %s:" % REPORT_PATH.name)
        with open(REPORT_PATH, "r", encoding="utf-8", errors="replace") as f:
            for line in f.read().splitlines()[-5:]:
                print("  " + line)


def cmd_arm(policy, state):
    lim = policy.get("limits", {})
    print("Страж сейчас: %s" % ("ослаблен" if policy.get("arm") else "строгий"))
    print("Ослабление означает: Марфа и watchdog могут сами запускать ТОЛЬКО сценарии белого списка:")
    for s in WHITELIST:
        print("  - %s" % s)
    print("Лимиты: %s действий/час; %s неудачи подряд -> страж зажимается; каждый провал -> откат и перепроверка."
          % (lim.get("max_actions_per_hour", 6), lim.get("max_consecutive_failures", 2)))
    try:
        ans = input("Ослабить стража? (да/нет): ").strip().lower()
    except EOFError:
        ans = "нет"
    if ans in ("да", "y", "yes", "д", "lf"):  # lf -- на случай раскладки
        policy["arm"] = True
        policy.pop("_disarmed_reason", None)
        save_policy(policy)
        state["consecutive_failures"] = 0
        save_state(state)
        print("Готово: страж ослаблен. Теперь: python marfa_selfheal.py check")
        report("страж ослаблен вручную (arm)")
    else:
        print("Отменено -- страж остаётся в строгом режиме.")


def cmd_disarm(policy):
    disarm(policy, "хозяйка попросила зажать", incident=False)
    print("Страж в строгом режиме. Самолечение выключено.")


def cmd_watchdog(policy, state):
    print("watchdog: обходим дом...")
    qc = quick_check(policy)
    for name in ("brain", "panel", "eyes"):
        v = qc.get(name) or {}
        if v.get("ok") is True:
            print("watchdog: %s -- жив" % name)
            continue
        if v.get("ok") is None:
            print("watchdog: %s -- не настроен, пропускаю" % name)
            continue
        scenario = {"brain": "restart_brain", "panel": "restart_panel", "eyes": "restart_eyes"}[name]
        if name == "brain":
            argv, err = brain_command(policy)
            if not err:
                info = brain_info(argv)
                if info.get("model") and not resolve_maybe(info["model"]).exists():
                    scenario = "patch_model_path"
        done = run_fix(policy, state, scenario, via="watchdog")
        if name == "brain" and not done and scenario == "restart_brain" and policy.get("arm"):
            print("watchdog: мозг не поднялся простым рестартом -- пробую план Б")
            run_fix(policy, state, "brain_oom_fallback", via="watchdog")
    qc_end = quick_check(policy)
    alive = [n for n in ("brain", "panel", "eyes") if (qc_end.get(n) or {}).get("ok") is True]
    dead = [n for n in ("brain", "panel", "eyes") if (qc_end.get(n) or {}).get("ok") is False]
    print("watchdog: обход закончен. Живы: %s. Не отвечают: %s. Журнал: %s"
          % (", ".join(alive) or "-", ", ".join(dead) or "-", REPORT_PATH))


def main():
    args = sys.argv[1:]
    mode = args[0] if args else ""
    if not mode or mode in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    if mode not in ("test", "init", "check", "status", "arm", "disarm", "fix", "rollback", "watchdog"):
        print("Неизвестный режим: %s\n" % mode)
        print(__doc__)
        return 2
    if not IS_WIN:
        print("ВНИМАНИЕ: это инструмент для Windows (C:\\Marfa); здесь часть функций недоступна.")
    log_path = setup_console(mode)
    policy = load_policy()
    state = load_state()
    print("=" * 60)
    print("marfa_selfheal | режим: %s | лог: %s" % (mode, log_path or "-"))
    print("страж: %s" % ("ослаблен (arm=true)" if policy.get("arm") else "строгий (arm=false)"))
    print("=" * 60)
    if mode == "test":
        cmd_test(policy, state)
    elif mode == "init":
        cmd_init(policy, state)
    elif mode == "check":
        cmd_check(policy, state)
    elif mode == "status":
        cmd_status(policy, state)
    elif mode == "arm":
        cmd_arm(policy, state)
    elif mode == "disarm":
        cmd_disarm(policy)
    elif mode == "fix":
        if len(args) < 2:
            print("укажи сценарий: python marfa_selfheal.py fix <сценарий>")
            print("белый список: %s" % ", ".join(WHITELIST))
            return 2
        scenario = args[1]
        if scenario not in SCENARIOS:
            print("нет такого сценария; белый список: %s" % ", ".join(WHITELIST))
            return 2
        run_fix(policy, state, scenario, via="fix")
    elif mode == "rollback":
        if len(args) < 2:
            print("укажи каталог бэкапа: python marfa_selfheal.py rollback <dir>")
            return 2
        ok, detail = perform_rollback(policy, args[1])
        print("откат: %s -- %s" % ("OK" if ok else "НЕ УДАЛСЯ", detail))
    elif mode == "watchdog":
        cmd_watchdog(policy, state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
