# -*- coding: utf-8 -*-
import re, subprocess, urllib.request, time, inspect, ast
from pathlib import Path

ROOT = Path(r"C:\Marfa")
rp = ROOT / "core" / "repair.py"
src = rp.read_text(encoding="utf-8")
orig = src

print("=== ensure_server ===")
try:
    from core import repair
    print(inspect.getsource(repair.ensure_server))
except Exception as e:
    print("ensure_server inspect err:", e)

# 1) Убираем старый сломанный _ensure_coder (если есть)
src = re.sub(r"\n\ndef _ensure_coder\(\):.*?(?=\ndef |\Z)", "\n", src, flags=re.S)

# 2) Добавляем новый надёжный _ensure_coder
new_helper = '''

def _kill_8085():
    try:
        import subprocess
        out = subprocess.check_output(["netstat", "-ano"], text=True, errors="ignore", encoding="cp866")
        for line in out.splitlines():
            if ":8085" in line and "LISTENING" in line.upper():
                pid = line.split()[-1]
                if pid.isdigit() and pid != "0":
                    subprocess.call(["taskkill", "/F", "/PID", pid])
    except Exception:
        pass


def _ensure_coder():
    """Поднять кодера (8085) по требованию. Сначала ensure_server(), потом запасной запуск."""
    import urllib.request, time, subprocess, json
    from core import config
    url = "http://127.0.0.1:%d/health" % int(getattr(config, "PORT_CODER", 8085))

    def _alive():
        try:
            urllib.request.urlopen(url, timeout=2).read()
            return True
        except Exception:
            return False

    if _alive():
        return True

    # убрать зависший процесс на 8085
    _kill_8085()

    # 1) штатный ensure_server()
    try:
        ok, msg = ensure_server()
        if ok and _alive():
            return True
    except Exception:
        pass

    # 2) запасной запуск из start_marfa.json
    try:
        cfg = json.loads((ROOT / "start_marfa.json").read_text(encoding="utf-8", errors="ignore"))
        cmd = cfg.get("coder_cmd", "")
    except Exception:
        cmd = ""

    def _run_cmd(c):
        if not c:
            return False
        subprocess.Popen(c, cwd=str(ROOT), shell=True, creationflags=0x08000000)
        for _ in range(45):
            if _alive():
                return True
            time.sleep(2)
        return False

    if cmd and _run_cmd(cmd):
        return True

    # 3) если 6ГБ VRAM не хватает (глаза + кодер) — запасной CPU-запуск
    if cmd:
        cpu_cmd = re.sub(r"-ngl\\s+\\d+", "-ngl 0", cmd)
        cpu_cmd = re.sub(r"-c\\s+\\d+", "-c 4096", cpu_cmd)
        _kill_8085()
        if _run_cmd(cpu_cmd):
            return True

    return False
'''

src = src.rstrip() + new_helper + "\n"

# 3) Чиним _ask_coder: гарантируем подъём кодера + повтор при обрыве
# убираем старую вставку _ensure_coder() если она есть в начале функции
src = re.sub(r'(def _ask_coder\([^\)]*\):\n(?:[ \t]*""".*?"""\n)?)[ \t]*_ensure_coder\(\)\n',
             r'\1', src, flags=re.S)

marker = "def _ask_coder("
i = src.find(marker)
if i != -1:
    # находим конец docstring/начала тела
    body_start = src.find("\n", i) + 1
    # если есть docstring, пропустить её
    rest = src[body_start:]
    if rest.lstrip().startswith('"""'):
        q1 = src.find('"""', body_start)
        q2 = src.find('"""', q1 + 3)
        if q2 != -1:
            body_start = src.find("\n", q2) + 1

    # вставляем _ensure_coder() + try/except вокруг requests.post
    # проще: заменить тело вызова requests.post на обёртку с retry
    new_call = '''    if not _ensure_coder():
        raise RuntimeError("кодер 8085 не поднялся (проверь VRAM и start_marfa.json)")
    try:
        r = requests.post(config.CODER_URL + "/v1/chat/completions",
                          json=body, timeout=config.CODER_TIMEOUT_SEC)
    except requests.exceptions.RequestException:
        _ensure_coder()
        r = requests.post(config.CODER_URL + "/v1/chat/completions",
                          json=body, timeout=config.CODER_TIMEOUT_SEC)'''

    old_post_pattern = r'[ \t]*r = requests\.post\(config\.CODER_URL \+ "/v1/chat/completions",\s*\n\s*json=body, timeout=config\.CODER_TIMEOUT_SEC\)'
    src2, n = re.subn(old_post_pattern, "\n" + new_call, src, count=1)
    if n:
        src = src2
    else:
        # если формат другой — вставим _ensure_coder() прямо перед первым requests.post
        src = src.replace("r = requests.post(config.CODER_URL", "if not _ensure_coder(): raise RuntimeError('кодер не поднялся')\n    r = requests.post(config.CODER_URL", 1)

# 4) проверка синтаксиса
ast.parse(src)

rp.with_suffix(".py.bak9").write_text(orig, encoding="utf-8")
rp.write_text(src, encoding="utf-8")
print("OK: repair.py обновлён (бэкап repair.py.bak9)")

# 5) Проверим, что coder_cmd/health работает через _ensure_coder
if "core.repair" in __import__("sys").modules:
    del __import__("sys").modules["core.repair"]
from core import repair as rep2
print("ensure_coder test:", rep2._ensure_coder())
try:
    import urllib.request
    print("coder 8085:", urllib.request.urlopen("http://127.0.0.1:8085/health", timeout=3).status)
except Exception as e:
    print("coder 8085 всё ещё не отвечает:", e)
print("=== DONE ===")