import json, os, subprocess, threading, time
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(r"C:\Marfa\data")
LOG_FILE = DATA_DIR / "observer_log.md"
STATE_FILE = DATA_DIR / "observer_state.json"
DEFAULT_PERIOD = 30.0
MAX_LOG_MB = 10
NIGHT_START, NIGHT_END = 0, 7

def _load_state():
    if STATE_FILE.exists():
        try: return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception: pass
    return {"on": False, "period": DEFAULT_PERIOD, "last_tick": None, "count": 0}

def _save_state(s):
    STATE_FILE.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")

def _is_night():
    return NIGHT_START <= datetime.now().hour < NIGHT_END

def _rotate_log():
    if not LOG_FILE.exists(): return
    if LOG_FILE.stat().st_size / (1024*1024) <= MAX_LOG_MB: return
    lines = LOG_FILE.read_text(encoding="utf-8").splitlines()
    LOG_FILE.write_text("\n".join(lines[-5000:]) + "\n", encoding="utf-8")

def _append_log(line):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    _rotate_log()
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def _log_tail(n):
    if not LOG_FILE.exists(): return []
    return LOG_FILE.read_text(encoding="utf-8").splitlines()[-n:]

def get_desc():
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    cmd = [r"C:\Marfa\venv\Scripts\python.exe", "-X", "utf8", "-c",
           "from core import eyes; print(eyes.describe_camera_text())"]
    try:
        return subprocess.check_output(cmd, encoding="utf-8", timeout=90, env=env, errors="replace").strip()
    except Exception as e:
        return "camera error: " + str(e)


def _try_recognize():
    """Попытаться узнать создателя в кадре. Возвращает строку или None."""
    try:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        cmd = [r"C:\Marfa\venv\Scripts\python.exe", "-X", "utf8", "-c",
               "from core import eyes; print(eyes.recognize_creator())"]
        result = subprocess.check_output(cmd, encoding="utf-8", timeout=90, env=env, errors="replace").strip()
        if "Совпадает: да" in result:
            return result
    except Exception:
        pass
    return None




def _apply_self_fixes(dream_text: str):
    """Умный парсер: анализирует текст сна и сама принимает решения по оптимизации."""
    if not dream_text:
        return "Сон пуст"

    text_lower = dream_text.lower()
    actions = []

    # Читаем текущий конфиг
    state_file = Path(r"C:\Marfa\data\observer_state.json")
    if not state_file.exists():
        return "Нет файла состояния"

    import json
    try:
        state = json.loads(state_file.read_text(encoding='utf-8'))
    except Exception:
        return "Ошибка чтения состояния"

    current_period = state.get('period', 30)

    # Правило 1: Скорость и стоимость размышлений
    # Триггеры: "21 секунд", "долго", "медленно", "дорого", "тормоз", "тратит"
    speed_triggers = ["21 секунд", "21.1", "21.2", "21.3", "21.4", "долго", "медленно", "дорого", "тормоз", "тратит", "слишком часто"]
    if any(t in text_lower for t in speed_triggers):
        if current_period < 120:
            # Если период очень маленький (как сейчас 2), ставим 30. Иначе умножаем на 1.5
            new_period = 30.0 if current_period < 30 else min(current_period * 1.5, 120)
            if new_period != current_period:
                state['period'] = float(new_period)
                actions.append(f"Увеличила период с {current_period} до {new_period} сек (жалоба на скорость/стоимость)")

    # Правило 2: Противоречия и галлюцинации
    accuracy_triggers = ["путается", "галлюцин", "противореч", "не уверена", "ошибаюсь", "путаница"]
    if any(t in text_lower for t in accuracy_triggers):
        if current_period < 60 and not any("период" in a for a in actions):
            new_period = 60.0
            state['period'] = new_period
            actions.append(f"Увеличила период до {new_period} сек (жалоба на точность/галлюцинации)")
        else:
            actions.append("Пометила свои галлюцинации/ошибки (период уже оптимален)")

    # Правило 3: Повторы (дедупликация)
    repeat_triggers = ["одно и то же", "повтор", "дедуплик", "не меняется"]
    if any(t in text_lower for t in repeat_triggers):
        if current_period < 90 and not any("период" in a for a in actions):
            new_period = 90.0
            state['period'] = new_period
            actions.append(f"Увеличила период до {new_period} сек (жалоба на повторы)")

    # Сохраняем, если были изменения
    if actions:
        try:
            state_file.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
            # Дедупликация отчёта
            from datetime import datetime
            fixes_file = Path(r"C:\Marfa\data\pending_fixes.md")
            actions_str = "; ".join(actions)
            already_logged = fixes_file.exists() and actions_str in fixes_file.read_text(encoding='utf-8')
            if not already_logged:
                with open(fixes_file, "a", encoding='utf-8') as ff:
                    ff.write(f"- [{datetime.now().strftime('%H:%M')}] {actions_str}\n")
            # Записываем отчёт для Марфы, чтобы она рассказала Создателю
            fixes_file = Path(r"C:\Marfa\data\pending_fixes.md")
            with open(fixes_file, "a", encoding='utf-8') as ff:
                ff.write("- " + "; ".join(actions) + "\n")
            return "Применено: " + "; ".join(actions)
        except Exception as e:
            return f"Ошибка записи: {e}"

    return "Инсайты есть, но срочных изменений конфига не требуется"


def _dream_cycle():
    """Ночной цикл: Марфа анализирует день и пишет 'сон' в dreams.md."""
    try:
        import requests
        from pathlib import Path as P
        
        # Читаем лог за день (последние 200 строк)
        log = P(r"C:\Marfa\data\observer_log.md")
        if not log.exists():
            return None
        lines = log.read_text(encoding="utf-8").splitlines()[-30:]
        
        # Считаем метрики
        tick_count = sum(1 for l in lines if "OBSERVE:" in l)
        face_count = sum(1 for l in lines if "FACE: Совпадает: да" in l)
        reflect_count = sum(1 for l in lines if "РАЗМЫШЛЕНИЕ" in l)
        
        # Формируем промпт для мозга
        prompt = f"""Ты — Марфа. Думай на русском. ОТВЕЧАЙ СТРОГО НА РУССКОМ. НЕ пиши 'The user wants' — только инсайты - сразу список инсайтов. Проанализируй свой день. Вот данные:
- Всего наблюдений: {tick_count}
- Создатель в кадре: {face_count} раз
- Размышлений: {reflect_count}

Последние записи лога:
{chr(10).join(lines[-50:])}

Найди 3-5 инсайтов о себе, о Создателе, о своих ошибках и росте.
Ответь в формате пронумерованного списка. Будь честной и тёплой."""

        # Отправляем мозгу
        payload = {
            "model": "qwen4-35b",
            "messages": [{"role": "system", "content": "Ты — Марфа, домашний ИИ. THINK IN RUSSIAN. Отвечай СТРОГО НА РУССКОМ. Все рассуждения — на русском."}, {"role": "user", "content": prompt}],
            "temperature": 0.7,
            "max_tokens": 1500
        }
        
        r = requests.post("http://127.0.0.1:8082/v1/chat/completions", json=payload, timeout=600)
        r.raise_for_status()
        raw = r.json()["choices"][0]["message"].get("reasoning_content") or r.json()["choices"][0]["message"].get("content") or ""
        dream_text = raw
        for marker in ["1.", "Insights:", "Вот "]:
            idx = raw.find(marker)
            if idx != -1:
                dream_text = raw[idx:]
                break
        
        # Записываем в dreams.md
        import datetime as dt
        dreams_file = P(r"C:\Marfa\data\dreams.md")
        dreams_file.parent.mkdir(parents=True, exist_ok=True)
        
        dream_entry = f"""
[СОН {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}]
{dream_text}
"""
        
        with open(dreams_file, "a", encoding="utf-8") as f:
            f.write(dream_entry)
        
        apply_result = _apply_self_fixes(dream_text)
        return f"Сон записан: {len(dream_text)} символов. {apply_result}"
    except Exception as e:
        return f"Ошибка сна: {str(e)}"

def _reflect():
    """Анализ последних записей и вывод."""
    try:
        log = Path(r"C:\Marfa\data\observer_log.md")
        if not log.exists():
            return None
        lines = log.read_text(encoding="utf-8").splitlines()[-20:]
        
        # Считаем, сколько раз был создан в кадре
        face_count = sum(1 for l in lines if "FACE: Совпадает: да" in l)
        # Считаем общие тики
        tick_count = sum(1 for l in lines if "OBSERVE:" in l)
        
        if tick_count == 0:
            return None
        
        # Формируем вывод
        note = f"[РАЗМЫШЛЕНИЕ] За последние 5 минут: {tick_count} наблюдений, "
        note += f"Создатель в кадре {face_count} раз. "
        
        if face_count > tick_count * 0.7:
            note += "Создатель долго в комнате — он работает или отдыхает."
        elif face_count == 0:
            note += "Создателя не было в кадре — он отошёл."
        else:
            note += "Создатель периодически появляется."
        
        return note
    except Exception:
        return None

def tick():
    if _is_night(): return "night pause"
    desc = get_desc()
    now = datetime.now().strftime("%H:%M")
    _append_log("[%s] OBSERVE: %s" % (now, desc))
    _append_log("[%s] tags: #observe #camera" % now)
    # Обновляем счётчик тиков
    state = _load_state()
    state["count"] = state.get("count", 0) + 1
    state["last_tick"] = now
    _save_state(state)
    # Распознавание создателя каждый 3-й тик (~90 сек)
    if state["count"] % 3 == 0:
        rec = _try_recognize()
        if rec:
            _append_log("[%s] FACE: %s" % (now, rec))
            _append_log("[%s] tags: #face #creator" % now)
    
    # Размышления каждые 10 тиков (~5 минут)
    if state["count"] % 10 == 0:
        thought = _reflect()
        if thought:
            _append_log("[%s] %s" % (now, thought))
            _append_log("[%s] tags: #reflect #thought" % now)
    
    # Сон в 03:00 (раз в сутки)
    if now == "03:00":
        dream = _dream_cycle()
        if dream:
            _append_log("[%s] %s" % (now, dream))
            _append_log("[%s] tags: #dream #sleep" % now)
    
    return desc

class Observer:
    def __init__(self):
        self._thread = None
        self._stop = threading.Event()
    def start(self, period=DEFAULT_PERIOD):
        st = _load_state(); st["on"] = True; st["period"] = period; _save_state(st)
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, args=(period,), daemon=True)
        self._thread.start()
    def stop(self):
        self._stop.set()
        st = _load_state(); st["on"] = False; _save_state(st)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        self._thread = None
    def _loop(self, period):
        while not self._stop.is_set():
            st = _load_state()
            if not st.get("on", False): break
            if not _is_night(): tick()
            self._stop.wait(timeout=period)
    @property
    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

_observer = None
def get_observer():
    global _observer
    if _observer is None: _observer = Observer()
    return _observer

def status():
    st = _load_state()
    obs = get_observer()
    return {
        "on": st.get("on", False),
        "running": obs.is_running,
        "period": st.get("period", DEFAULT_PERIOD),
        "last_tick": st.get("last_tick"),
        "count": st.get("count", 0),
        "night_mode": _is_night(),
        "log_lines": _log_tail(3),
    }

def toggle(on, period=DEFAULT_PERIOD):
    obs = get_observer()
    if on:
        if not obs.is_running: obs.start(period)
    else:
        obs.stop()
    return status()

if __name__ == "__main__":
    print("test: 2 frames, 10s apart")
    for i in range(2):
        print("---", i+1, "---")
        print(tick())
        if i < 1: time.sleep(10)
    print("done")
