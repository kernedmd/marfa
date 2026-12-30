# -*- coding: utf-8 -*-
"""core/brain.py — МОЗГ ДОМА (ТЗ 3.2, ADR-002): клиент 8082, строгий JSON, фоллбэк.

Восстановлен 2026-11-18 по контракту tests/test_brain.py (канон v9.3):
- chat(): обычный трек, генерация не выше бюджета 768 (0.7 — фикс §15);
- ask_json(): строгий JSON, при браке — повтор с укором, regex-спасение ЗАПРЕЩЕНО;
- фоллбэк №37: провайдер с available()/ask() подставляется снаружи (GigaChat);
- usage_tokens(): честный расход из сырого ответа сервера.

СКОРОСТЬ v1 (22.11, доклад Создателя «ответ через две минуты — это очень
долго»): у чат-ответа — СВОЙ бюджет первого захода (BRAIN_ANSWER_TOKENS,
320): краткий ответ на CPU стоит ~40 с, а не две минуты. Обрезанный
JSON — не приговор: повтор уходит с полным бюджетом (обрезка — одна
из причин брака, лечится местом, а не укором). Стрим: ask_json(on_text)
печатает ответ в эфир ЖИВЬЁМ — чат видит рождение текста по мере
генерации, а не после последнего токена.
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path
from typing import Callable, Optional

from core import config, loghygiene


class BrainError(Exception):
    """Мозг не ответил или ответил не-JSON. Наверх уходит как честная ошибка."""


def _log_brain_call(kind: str, raw_full: str, stripped: str,
                    usage, secs: float, ok: bool,
                    decision=None) -> None:
    """ЖУРНАЛ МОЗГОВОГО ТРАФИКА (23.11, ночь): logs/brain_log.jsonl,
    одна строка на КАЖДУЮ генерацию — токены, секунды, ДУМАНИЕ (сколько
    символов срезано think-блоками), ответ ЦЕЛИКОМ, действие.

    Урок живого лога: Создатель спросил «что она сгенерировала на
    179 токенов — там может быть нормальный ответ, который не дошёл?» —
    а дому нечем было ответить: brain-лога не существовало, обещание
    «хвост brain» из анти-эхо указывало в пустоту. Теперь вопрос
    проверяем: «хвост brain ui_action» покажет, что было в answer,
    а think_chars отличит невидимое думание от пропавшего ответа.

    Ф81 «ЧЕСТНАЯ ПУСТОТА» (день-12, живой лог Создателя: «мозг
    вернулся с пустым ответом дважды — 21 ток и пусто»): журнал
    записывает СЫРУЮ УЛИКУ — что именно прислал мозг, когда ответ
    пуст или это не-json. Прежде слово «пустой ответ» говорило,
    ЧТО случилось, но не КАК: null? пустая строка? русский ключ
    «ответ»? без улики лечение — телепатия. Теперь note несёт
    повод, raw — вещдок: «хвост brain пустой ответ» показывает
    правду целиком.

    Файл не записался — разговор живёт дальше: журнал — правда для
    архива, не орган дыхания. note — человеческая метка повода
    («пустой ответ», «не-json»), чтобы фильтр хвоста находил строку
    словами, а не по пунктуации."""
    try:
        ptok = ctok = 0
        if isinstance(usage, dict):
            try:
                ctok = int(usage.get("completion_tokens") or 0)
            except (TypeError, ValueError):
                ctok = 0
            try:
                ptok = int(usage.get("prompt_tokens") or 0)
            except (TypeError, ValueError):
                ptok = 0
        answer = None
        action = None
        if isinstance(decision, dict):
            a = decision.get("answer")
            if isinstance(a, str):
                answer = a
            elif a is not None:
                # КРУГ 36 (аудит): не-строка (список/число) — сериализуем,
                # а не роняем журнал: прежде (dict or "").strip() давал
                # AttributeError и САМАЯ ЦЕННАЯ для диагностики строка
                # (мозг ответил криво) терялась молча
                try:
                    answer = json.dumps(a, ensure_ascii=False)
                except Exception:
                    answer = str(a)
            act = decision.get("action")
            if isinstance(act, dict):
                action = json.dumps(act, ensure_ascii=False)[:1000]
        if answer is not None and len(answer) > 4000:
            # КРУГ 36 (аудит): обрезка журнала — с честным маркером,
            # а не молчаливая (шапка обещает «ответ ЦЕЛИКОМ»)
            answer = answer[:4000] + "…[обрезано журналом]"
        note = ""
        if ok and isinstance(decision, dict) and not (answer or "").strip() \
                and not isinstance(decision.get("action"), dict):
            note = "пустой ответ"
        if not ok:
            note = "не-json"
        rec = {
            "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "kind": kind,
            "secs": round(float(secs), 1),
            "prompt_tokens": ptok,
            "completion_tokens": ctok,
            "think_chars": max(0, len(raw_full or "") - len(stripped or "")),
            "ok": bool(ok),
            "note": note,
            "answer": answer,
            "action": action,
        }
        # Ф81: улика — только по поводу (пусто/не-json): честный ответ
        # и так лежит в answer целиком, дублировать его сырой копией —
        # платить журнал вдвое за каждое слово разговора
        if note:
            rec["raw"] = (stripped or "")[:600]
        p = Path(config.BRAIN_LOG_FILE)
        # Ф96 (круг 17): журнал — копилка, пишет через ЕДИНУЮ дверь
        # ротации (loghygiene.append_line): живёт месяцами — диск не
        # бесконечен; закон 8 МБ × 3 архива, страж-хеш-цепь exempt
        loghygiene.append_line(p, json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass   # журнал — не орган дыхания; разговор живёт дальше


def _extract_content(data) -> str:
    """H6 аудита: сервер вернул 200 с телом без choices ("error", пустой
    список) — это BrainError с честным диагнозом, а не KeyError.
    «Мозг недоступен» и «мозг ответил криво» — разные болезни, разное
    лечение: вторая лечится ретраем, первая — доктором.

    КРУГ 36 (аудит): тип content проверяется. null → "" (терпимо);
    список мультимодальных частей → текстовые части склеиваются
    (прежде list улетал в _strip_think и ронял ход TypeError'ом,
    который сверху назывался «мозг недоступен» — врал о том, кто
    сломался); прочее — честный BrainError.
    """
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as e:
        raise BrainError("мозг вернул ответ без choices (%s): %s"
                         % (type(e).__name__, str(data)[:200]))
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for p in content:
            if isinstance(p, str):
                parts.append(p)
            elif isinstance(p, dict) and isinstance(p.get("text"), str):
                parts.append(p["text"])
        return "".join(parts)
    raise BrainError("мозг вернул content не-текстом (%s): %s"
                     % (type(content).__name__, str(content)[:160]))


# ---------------------------------------------------------------
# №9 «Темперамент из доктрины»: настроение Марфы читается из
# data/creator_doctrine.json (поле mood), а не зашито в код.
# Создатель может сделать её живее (temperature выше) или строже
# (ниже) правкой одного файла — без правки кода дома.
# Нет файла / нет поля / брак — характер по умолчанию: 0.7 (§15).
# ---------------------------------------------------------------
DEFAULT_TEMPERATURE = 0.7
# Фикс сэмплинга Qwen3 БЕЗ мышления (мастер-ТЗ §15, таблица
# разработчиков): temp 0.7, top_p 0.8. Старый дом жил на 0.3 — это
# температура С мышлением; без него ответы сохнут и повторяются
# («Как я могу вам помочь?» из живого лога 23.11 — симптом этого).
# Характер из доктрины Создателя перекрывает дефолт — воля важнее.
DEFAULT_TOP_P = 0.8

# Qwen3 умеет «думать вслух» блоками <think>…</think> ДО ответа.
# Грамматика json_object обычно не пускает их в генерацию, но не все
# сборки сервера держат грамматику: пустой think-блок перед JSON —
# самый дешёвый способ угробить парс и заплатить минутой ретрая.
# Стриппер — страховка, не режим.
_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
# КРУГ 36 (аудит): обрезанная по max_tokens генерация оставляет
# НЕЗАКРЫТЫЙ think-блок (хвоста нет) — JSON после него не парсился,
# ретрай сжигал ход. Незакрытый блок тянем до конца текста: ответа
# после него всё равно не бывает.
_THINK_OPEN_RE = re.compile(r"<think>.*$", re.DOTALL)


def _strip_think(raw: str) -> str:
    """Убрать think-блоки Qwen3 — закрытые И оборванный хвост."""
    s = _THINK_RE.sub("", raw or "")
    s = _THINK_OPEN_RE.sub("", s)
    return s.strip()


# ---------------------------------------------------------------
# КРУГ64 «ДОДЕЛАЙ ОТВЕТ» (24.12.2026; жалоба Создателя: «марфа
# недоделывает, она пишет минуту и прекращает диалог в чате»).
# Первый заход чата живёт на BRAIN_ANSWER_TOKENS (320 ток ≈ минута
# живой печати на CPU): содержательный ответ длиннее — генерация
# рвалась ПОСЕРЕДИНЕ строки, JSON не парсился, и после ретрая ход
# умирал на «мозг не дал валидный JSON за 2 попытки»: минута письма
# летела в корзину, диалог обрывался на «Ошибка». Лекарства круга:
#   1) СПАСАТЕЛЬ ОБРЫВА: ответ, обрезанный по length, — не мусор:
#      недописанная строка «answer» достаётся из обломков JSON и едет
#      Создателю с честной меткой обрыва и путём лечения («продолжи»);
#   2) ЖИВОЙ ЧЕРНОВИК БЕЗ СКАФАНДРА: превью стрима не показывает
#      «{"answer": "…» — Создатель читает слова Марфы, а не JSON;
#   3) ЗАКОН ДЫШИТ (в ask_json): слова Создателя — честный пятый член
#      закона контекста с живым клампом — сервер больше не съедает
#      ЯДРО молчаливой резкой (ADR-005).
# ---------------------------------------------------------------

BRAIN_CUT_NOTE = (
    "\n\n…(не дописала: ответ оказался длиннее бюджета печати и "
    "оборвался. Скажи «продолжи» — продолжу ровно с места обрыва, "
    "не пересказывая.)"
)

_SALVAGE_KEYS = ("answer", "text", "ответ", "reply")
_PREVIEW_HEAD_RE = re.compile(r'"(?:answer|text|ответ|reply)"\s*:\s*"')


def _finish_reason(data) -> str:
    """КРУГ64: почему генерация кончилась. «length» — ответ ОБРЕЗАН по
    бюджету (не мусор!), «stop» — модель закрыла ответ сама."""
    try:
        fr = data["choices"][0].get("finish_reason")
        return str(fr) if fr else ""
    except (KeyError, IndexError, TypeError, AttributeError):
        return ""


def _preview_clean(acc: str) -> str:
    """КРУГ64: черновик без JSON-скафандра. Мозг печатает ответ внутри
    «{"answer": "…"}» — прежде Создатель смотрел на скобки и кавычки,
    а при обрыве — на замороженный посередине JSON. Смотрю на голову
    накопленного текста: начался объект с ключом ответа — снимаю
    скафандр до первой буквы ответа. Собрался ЦЕЛИКОМ (фолббэк без SSE / последний кадр) — показываю чистое значение ответа. Не JSON — отдаю как есть."""
    s = (acc or "").lstrip()
    if not s.startswith("{"):
        return acc or ""
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            for _k in _SALVAGE_KEYS:
                _v = obj.get(_k)
                if isinstance(_v, str) and _v.strip():
                    return _v
    except Exception:
        pass
    m = _PREVIEW_HEAD_RE.search(s[:300])
    if not m:
        return s
    return s[m.end():]


def _salvage_cut_answer(raw: str) -> str:
    """КРУГ64 «СПАСАТЕЛЬ ОБРЫВА»: из обломков обрезанного JSON достать
    недописанную строку ответа. Ищу ключ («answer»/«text»/«ответ»/
    «reply»), читаю значение с простыми escape до честной кавычки
    (значение успело закрыться — резали хвост объекта) или до обрыва.
    Оборванный хвост подрезаю по границе предложения, когда огрызок
    короток. Пусто — «спасать нечего» (не всякий брак — обрыв)."""
    s = (raw or "").strip()
    if not s.startswith("{"):
        return ""
    best = ""
    for key in _SALVAGE_KEYS:
        i = s.find('"%s"' % key)
        if i < 0:
            continue
        m = re.match(r'\s*:\s*"', s[i + len(key) + 2:])
        if not m:
            continue
        chunk = s[i + len(key) + 2 + m.end():]
        out = []
        k = 0
        while k < len(chunk):
            ch = chunk[k]
            if ch == '"' and (k == 0 or chunk[k - 1] != "\\"):
                break      # значение закрылось — дальше резали хвост JSON
            if ch == "\\" and k + 1 < len(chunk):
                out.append({"n": "\n", "t": "\t", "r": "\r",
                            '"': '"', "\\": "\\", "/": "/"}.get(
                                chunk[k + 1], chunk[k + 1]))
                k += 2
                continue
            out.append(ch)
            k += 1
        text = "".join(out)
        if len(text) > len(best):
            best = text
    best = best.strip()
    if len(best) < 2:
        return ""
    cut = max(best.rfind(". "), best.rfind("! "), best.rfind("? "),
             best.rfind(".\n"), best.rfind("…"))
    if 0 <= cut < len(best) - 1 and len(best) - cut <= 160:
        best = best[:cut + 1].rstrip()
    return best


def is_refusal(err_text: str) -> bool:
    """Соединение ОТКЛОНЕНО — сервер мозга не слушает порт.

    WinError 10061 на машине Создателя (живой лог 23.11, день-8:
    «мозг недоступен» после §15-рестарта), errno 111 «Connection
    refused» в песочнице — одна болезнь: сервер выключен, грузится
    или его команду старта отвергла сборка. Таймаут («timed out») —
    ДРУГАЯ болезнь: медленное честное думание, ему дозвон противопоказан.
    """
    t = (err_text or "").lower()
    return ("10061" in t or "connection refused" in t
            or "connectionrefusederror" in t
            or "actively refused" in t)


def _urlopen(req, timeout: float):
    """urlopen с честным дозвоном: отказ соединения — не приговор.

    Мозг на CPU поднимается десятками секунд — панель, спросившая
    раньше, чем порт ожил, не имеет права ронять ход первым же
    «нет ответа»: дозваниваемся снова с паузой (закон дома
    BRAIN_CONNECT_RETRIES × BRAIN_CONNECT_BACKOFF_SEC). Эфиру
    говорится честно, ЧТО происходит (stage вне хода — тихий no-op:
    голосовой трек и тесты не шумят). Всё, что НЕ отказ соединения
    (таймаут, HTTP-ошибка, кривой ответ), — без дозвона: у каждой
    болезни своё лечение (урок H6: «недоступен» и «кривой» — разные).
    """
    attempts = max(1, int(config.BRAIN_CONNECT_RETRIES))
    backoff = max(0.0, float(config.BRAIN_CONNECT_BACKOFF_SEC))
    # КРУГ 36 (аудит 329): тестовой ветки в боевом коде больше НЕТ —
    # PYTEST_CURRENT_TEST наследуется дочерними процессами (run_python)
    # и менял поведение проды. Скорость батареи живёт в conftest.py:
    # автопесочница обнуляет BRAIN_CONNECT_BACKOFF_SEC.
    for i in range(attempts):
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except Exception as e:
            if i >= attempts - 1 or not is_refusal(str(e)):
                raise
            try:
                from core import progress
                progress.stage(
                    "мозг не отвечает на порту (грузится?) — дозваниваюсь,"
                    " попытка %d из %d…" % (i + 2, attempts))
            except Exception:
                pass          # эфир молчит — дозвон живёт
            if backoff:
                time.sleep(backoff)
    # недостижимо при attempts >= 1 (последняя попытка либо вернёт,
    # либо зареизит выше) — оставлен как броня на случай attempts <= 0
    # будущей правкой (аудит: мёртвый код — честно помечен, не молчит)
    raise BrainError("мозг не дозвонился за %d попыток" % attempts)


# МЯГКИЙ ПЕРЕКЛЮЧАТЕЛЬ QWEN3 (двойное мышление, 23.11): «/no_think» в
# системном промпте — модель сама закрывает thinking-блок пустым и
# печатает только ответ. Работает на ЛЮБОЙ сборке сервера (в отличие
# от chat_template_kwargs, которому нужен --jinja): мягкий переключатель
# зашит в саму модель. Докупка статичная — KV-кэш цел.
_NO_THINK = " /no_think"


def _trim_for_context(messages: list) -> list:
    """Н19: аварийная обрезка при 500 «Context size has been exceeded».

    Система — до бюджета системы, история — последние два хода, каждый
    ход — до остатка контекста. Бюджет контекста (закон 0.3) не меняем.
    """
    if not isinstance(messages, list) or not messages:
        return messages
    out = []
    rest = messages
    if messages[0].get("role") == "system":
        c = messages[0].get("content", "") or ""
        lim = config.PROMPT_BUDGET_TOKENS * config.CHARS_PER_TOKEN_EST
        out.append({"role": "system", "content": c[:lim]})
        rest = messages[1:]
    tail = rest[-2:]
    room = (config.CONTEXT_TOKENS - config.GENERATION_BUDGET_TOKENS
            - config.CHAT_OVERHEAD_TOKENS
            - (config.token_estimate(out[0]["content"]) if out else 0))
    chars = max(200, room * config.CHARS_PER_TOKEN_EST)
    per = max(100, chars // max(1, len(tail)))
    for m in tail:
        out.append({"role": m.get("role", "user"),
                    "content": (m.get("content", "") or "")[:per]})
    return out


def _kill_thinking(payload: dict) -> None:
    """Выключить thinking Qwen3 — закон дома (BRAIN_THINKING=False).

    Урок живой переписки 23.11: «Привет! Марфа» стоил 273 токена —
    из них ~10 видимых. Остальное — невидимые thinking-блоки при
    2-6 ток/с на CPU: 80% времени хода Создатель ждал МЫСЛИ, которые
    никогда не показывались и в чат не попадали. Двойная страховка:
    (1) chat_template_kwargs — на серверах с --jinja выключает
    thinking в шаблоне; старые сборки поле молча игнорируют;
    (2) «/no_think» в системном промпте — мягкий переключатель
    самой модели, работает везде (докупка статичная — KV-кэш цел).

    Живёт НА УРОВНЕ МОДУЛЯ, а не методом класса: стрим, чат и
    ask_json зовут её одинаково (урок первой ревизии: метод класса
    из _post_stream звался голым именем — NameError на каждом
    стрим-ходе, то есть на КАЖДОМ ответе чата).
    """
    if config.BRAIN_THINKING:
        return                          # мышление включено волей дома
    payload["chat_template_kwargs"] = {"enable_thinking": False}
    msgs = payload.get("messages")
    if not isinstance(msgs, list) or not msgs:
        return
    for m in msgs:
        if isinstance(m, dict) and m.get("role") == "system":
            content = m.get("content")
            if isinstance(content, str) \
                    and not content.rstrip().endswith("/no_think"):
                m["content"] = content.rstrip() + _NO_THINK
            return
    # КРУГ 36 (аудит): список БЕЗ системного сообщения (органы зовут
    # chat() со своим списком — дневник, мысли) — /no_think некуда было
    # дописать, и они платили за невидимое думание. Вставляем
    # МИНИМАЛЬНУЮ статичную системную строку: дописка одинаковая
    # каждый ход — KV-кэш цел.
    msgs.insert(0, {"role": "system", "content": _NO_THINK.strip()})


def mood_params() -> dict:
    """Темперамент из доктрины Создателя. Валидно — берём, брак — молча дефолт.

    Формат в creator_doctrine.json:
        {"doctrine": "...", "mood": {"temperature": 0.6, "top_p": 0.8}}
    Границы здравого смысла: temperature 0.05..2.0, top_p 0.05..1.0 —
    всё, что вне, считаем опечаткой и игнорируем ЦЕЛИКОМ (полумеры
    из битого файла опаснее дефолта).
    """
    try:
        raw = Path(config.DOCTRINE_FILE).read_text(encoding="utf-8")
        mood = (json.loads(raw) or {}).get("mood")
        if not isinstance(mood, dict):
            return {}
        t = float(mood.get("temperature", DEFAULT_TEMPERATURE))
        if not (0.05 <= t <= 2.0):
            return {}
        out = {"temperature": t}
        if "top_p" in mood:
            p = float(mood["top_p"])
            if not (0.05 <= p <= 1.0):
                # КРУГ 36 (аудит): полумеры опаснее дефолта — докстринг
                # теперь правда: битый top_p роняет ХАРАКТЕР ЦЕЛИКОМ,
                # а не «температура живёт, top_p тихо дефолт»
                return {}
            out["top_p"] = p
        return out
    except Exception:   # нет файла, битый JSON, не те типы — дефолт
        return {}


class BrainClient:
    def __init__(self, brain_url: str = "") -> None:
        # brain_url: переопределение для тестов (фальшивый сервер);
        # пустая строка -> адрес из закона дома (core/config.py).
        # КРУГ 36 (аудит): хвостовой «/» срезается — прежде MARFA_BRAIN_URL
        # со слэшем превращал /health в //health и врал 404
        self.url = (brain_url or config.BRAIN_URL).rstrip("/")
        self.fallback = None  # провайдер фоллбэка (№37): available() + ask(prompt)
        # последний честный расход (usage ответа) — для штампа «N ток»
        self.last_usage: dict = {}
        # Ф81 (день-12): сырой ответ последней генерации ПОСЛЕ think-стриппера —
        # улика для агента. Пустой ответ — это класс болезней (null, "",
        # чужой ключ «ответ»), и укол обязан знать, КАКАЯ случилась,
        # а не бить наугад общим «ответь по существу» (живой лог 24.11:
        # дважды пусто на «почему или проверка?» — 21 ток сгорел зря)
        self.last_raw: str = ""

    # ---------- транспорт ----------

    def _post(self, path: str, payload: dict) -> dict:
        """POST JSON к llama-server. Любая поломка -> BrainError.

        Таймаут — из закона дома (BRAIN_TIMEOUT_SEC, 300 с): Pascal-мозг
        честно думает минутами, обрывать его на 120-й секунде — ложь
        (урок переписки 22.11: «изучи себя» обрывалось ровно так).
        """
        req = urllib.request.Request(
            self.url + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with _urlopen(req, timeout=config.BRAIN_TIMEOUT_SEC) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except BrainError:
            raise
        except Exception as e:
            raise BrainError(str(e))

    # ---------- доступность ----------

    def health(self) -> bool:
        try:
            with urllib.request.urlopen(self.url + "/health", timeout=5) as r:
                return r.status == 200
        except Exception:
            return False

    # ---------- стрим (СКОРОСТЬ v1): ответ печатается живьём ----------

    def _post_stream(self, path: str, payload: dict,
                     on_text: Callable[[str], None]) -> dict:
        """POST со стримом SSE: дельты текста летят в on_text ПО МЕРЕ
        генерации — чат показывает рождение ответа, не тишину.

        Возвращает тот же словарь, что _post (content собран из дельт).
        Сервер проигнорировал "stream" и ответил обычным JSON — читаем
        целиком и зовём on_text один раз: превью всё равно состоится,
        пусть и разом (фоллбэк-честность, фейк-сервер тестов живёт так).
        Поломка on_text НЕ рвёт запрос: превью — косметика, мышление —
        работа (закон эфира).

        КРУГ 36 (аудит 315/319/326/327): у генерации — НАСТЕННЫЕ ЧАСЫ:
        сокетный таймаут ловит тишину, но не сервер, капающий дельтой
        раз в 200 с — тот держал воркер бесконечно; ошибки сервера
        ({"error": …}) не глотаются — пустой ответ выдавался за
        «мозг промолчал»; finish_reason читается и едет в ответ
        (обрезка по длине ≠ кривой JSON — разное лечение); on_text —
        не чаще раза в 0.4 с (прежде — на КАЖДОЙ дельте:
        "".join(chunks) пересобирал всю строку сотни раз и устраивал
        шквал I/O в эфир).
        """
        body = dict(payload)
        body["stream"] = True
        body["stream_options"] = {"include_usage": True}
        _kill_thinking(body)
        req = urllib.request.Request(
            self.url + path,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        # Н22: таймаут — по ПРОСТОЮ, не по настенной сумме. Сервер, капающий
        # дельтами (медленный CPU-мозг), жив: каждая строка сбрасывает idle-
        # таймаут. Общий потолок (3x) страхует от бесконечного стрима.
        idle = max(1.0, float(config.BRAIN_TIMEOUT_SEC))
        deadline = time.time() + idle
        total_deadline = time.time() + idle * 3
        try:
            with _urlopen(req, timeout=idle) as resp:
                chunks: list = []
                usage: dict = {}
                sse = False
                raw_lines: list = []
                finish_reason = ""
                last_emit = 0.0
                emitted = ""
                for line in resp:
                    raw_lines.append(line)
                    deadline = time.time() + idle   # живой стрим — не убиваем
                    if time.time() > total_deadline:
                        raise BrainError(
                            "стрим превысил общий потолок %.0f с — "
                            "разбей задачу на этапы (скажи архитектору)"
                            % (idle * 3))
                    text_line = line.decode("utf-8", errors="replace").strip()
                    if not text_line.startswith("data:"):
                        continue
                    sse = True
                    data_str = text_line[5:].strip()
                    if data_str == "[DONE]":
                        continue
                    try:
                        obj = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(obj, dict) and obj.get("error"):
                        raise BrainError("сервер мозга сказал: %s"
                                         % str(obj["error"])[:200])
                    if isinstance(obj.get("usage"), dict) and obj["usage"]:
                        usage = obj["usage"]
                    try:
                        choice = obj["choices"][0]
                    except (IndexError, KeyError, TypeError):
                        continue
                    if not isinstance(choice, dict):
                        continue
                    fr = choice.get("finish_reason")
                    if fr:
                        finish_reason = str(fr)
                    delta = choice.get("delta") or {}
                    piece = delta.get("content") or ""
                    if piece:
                        chunks.append(piece)
                        now = time.time()
                        if now - last_emit >= 0.4:      # троттлинг эфира
                            last_emit = now
                            try:
                                on_text(_preview_clean("".join(chunks)))
                                emitted = "".join(chunks)
                            except Exception:
                                pass      # превью сломалось — ответ живёт
                if not sse:
                    data = json.loads(
                        b"".join(raw_lines).decode("utf-8", errors="replace"))
                    content = _extract_content(data)
                    try:
                        on_text(_preview_clean(content))
                    except Exception:
                        pass
                    return data
                final = "".join(chunks)
                if final != emitted:
                    try:
                        on_text(_preview_clean(final))   # КРУГ64: слова, не JSON-скафандр
                    except Exception:
                        pass
                return {"choices": [{"message": {
                            "role": "assistant",
                            "content": final,
                            "finish_reason": finish_reason or None}}],
                        "usage": usage}
        except BrainError:
            raise
        except Exception as e:
            raise BrainError(str(e))

    # ---------- обычный чат ----------

    def chat(self, messages: list, gen_tokens: Optional[int] = None,
             temperature: Optional[float] = None,
             top_p: Optional[float] = None) -> str:
        """Чат без JSON-дисциплины. max_tokens не выше бюджета генерации (0.7).

        Температура: явный аргумент > настроение из доктрины (№9) > 0.7
        (§15: 0.3 — температура С мышлением; без него ответы сохнут —
        живой лог 23.11).
        top_p (фикс сэмплинга Qwen3, живой язык): явный аргумент >
        настроение из доктрины > параметр не шлётся вовсе.
        """
        cap = config.GENERATION_BUDGET_TOKENS
        # M1 аудита: gen_tokens=0/-1 не превращается в max_tokens=0
        # (сервер вернул бы пустоту или ошибку) — нижняя граница 1
        mt = cap if gen_tokens is None else max(1, min(int(gen_tokens), cap))
        mood = mood_params()
        temp = (float(temperature) if temperature is not None
                else mood.get("temperature", DEFAULT_TEMPERATURE))
        payload = {"messages": messages, "temperature": temp, "max_tokens": mt}
        top_p_val = (float(top_p) if top_p is not None
                     else mood.get("top_p", DEFAULT_TOP_P))
        if top_p_val is not None:
            payload["top_p"] = top_p_val
        _kill_thinking(payload)
        t0 = time.time()
        self.last_usage = {}   # КРУГ 36 (аудит): расход ПРОШЛОГО хода не
                               # прикидывается расходом этого на пути ошибки
        # Н19: chat-трек раньше не имел клампов контекста (они в ask_json) —
        # сервер возвращал 500 «Context size has been exceeded» и ход падал
        # в фоллбэк. Инфраструктурная броня: при переполнении режем историю
        # и повторяем один раз (бюджет контекста не меняем).
        try:
            data = self._post("/v1/chat/completions", payload)
        except Exception as e:
            if "context" in str(e).lower() or "exceeded" in str(e).lower():
                payload["messages"] = _trim_for_context(payload["messages"])
                data = self._post("/v1/chat/completions", payload)
            else:
                raise
        raw_full = _extract_content(data)
        stripped = _strip_think(raw_full)
        self.last_raw = stripped          # Ф81: улика последней генерации
        usage = data.get("usage")
        if isinstance(usage, dict):
            self.last_usage = {
                "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                "completion_tokens": int(usage.get("completion_tokens") or 0),
            }
        # КРУГ 36 (аудит): ответ чат-трека — В ЖУРНАЛЕ: прежде
        # decision=None и «хвост brain» был пуст для дневника, мыслей и
        # рефлексии, хотя шапка обещала «ответ ЦЕЛИКОМ»
        _log_brain_call("chat", raw_full, stripped, usage,
                        time.time() - t0, True, {"answer": stripped})
        return stripped

    # ---------- строгий JSON (ADR-002) ----------

    # КРУГ 41 (№481): ПРЕАМБУЛА — КОНСТАНТОЙ МОДУЛЯ и НА ДИЕТЕ.
    # Прежде ~1100 симв (~550 оценки) жили литералом внутри ask_json:
    # статичный текст ПОВЕРХ ядра, который не видел ни закон контекста,
    # ни «вес промпта» (система в отчётах была на преамбулу легче).
    # Теперь она поименована, посчитана (включена в потолок системы)
    # и ужата вдвое (~500 симв) без потери контрактов: кто ты (организм,
    # не «ассистент»), два формата ответа, ничего вне JSON, ключ только
    # "answer" латиницей и непустой (Ф82), приветствие — внутри JSON,
    # разговор — текстом, инструмент — по явной просьбе (Ф80).
    PREAMBLE = (
        "Ты — Марфа, домашний ИИ-организм в доме Создателя. "
        "Отвечай строго JSON: {\"answer\": \"текст\"} или "
        "{\"action\": {\"tool\": \"...\", \"args\": {...}}} — ничего вне JSON. "
        "Ключ ответа — только \"answer\", латиницей, значение — непустой "
        "текст (пустая строка и null — не ответ, Ф82). Просто здоровайся "
        "внутри JSON. Разговор о мыслях и правилах — отвечай ТЕКСТОМ; "
        "инструмент — только когда Создатель ЯВНО просит действие, и "
        "только с настоящими аргументами (Ф80)."
    )

    def ask_json(self, user_text: str, system_extra: str = "", retries: int = 2,
                 history: Optional[list] = None,
                 max_tokens: Optional[int] = None,
                 on_text: Optional[Callable[[str], None]] = None,
                 turn_context: str = "",
                 sampling: Optional[dict] = None) -> dict:
        """Спросить мозг и получить dict. Брак -> повтор с укором -> фоллбэк/ошибка.

        ADR-002: JSON, завёрнутый в посторонний текст, НЕ спасается регулярками —
        только честный повтор. Выдумывать ответ вместо мозга запрещено.
        №10: history — прошлые ходы [{role, content}], вставляются ПОСЛЕ
        системного промпта и ДО нового сообщения: префиксный KV-кэш цел,
        разговор не рвётся.

        Ф77 «СТАБИЛЬНЫЙ ПРЕФИКС» (день-11, живой лог: промпт 7419 ток,
        ответы 90-200 с): system_extra — только СТАТИКА (ядро+манифест+
        законы+доктрина); состояние дома и RAG ездят в turn_context —
        служебным блоком ВНУТРИ сообщения Создателя. Системный префикс
        не меняется от хода к ходу (часы состояния раньше рвали его
        КАЖДЫЙ ход — мозг пересчитывал все ~7400 ток заново),
        llama-server переиспользует KV-кэш: префилл хода падает до
        хвоста. Ф80 «закон инструмента» — в преамбуле: разговор о
        мыслях и правилах — текстом, инструмент — по явной просьбе.

        СКОРОСТЬ v1: max_tokens — бюджет ПЕРВОГО захода (чат Марфы живёт
        на BRAIN_ANSWER_TOKENS: краткость — часть закона дома); повторы
        уходят с полным бюджетом — обрезанный JSON лечится местом.
        on_text — стрим-превью: текст летит в эфир по мере генерации.
        """
        messages = [
            {"role": "system", "content": self.PREAMBLE + "\n" + system_extra},
        ]
        # КРУГ 41 (№481) — ЗАМОК СИСТЕМЫ: закон считает систему ЦЕЛИКОМ
        # (преамбула + ядро + доктрина). Прежде преамбула ехала поверх
        # ядра незамеченной: build_system мерил только system_extra, и
        # «вес промпта» говорил о системе на преамбулу легче. Замок
        # стоит на ГОТОВОМ сообщении — не верит вызывающему на слово.
        # Сработал — это ЧП дома (дрейф бюджета), честный отказ; в бою
        # его держит build_system с резервом под преамбулу (agent).
        sys_tok = config.token_estimate(messages[0]["content"])
        if sys_tok > config.PROMPT_BUDGET_TOKENS:
            raise BrainError(
                "система %d ток > бюджета %d — закон контекста 0.3, "
                "скажи архитектору" % (sys_tok, config.PROMPT_BUDGET_TOKENS))
        for t in (history or []):   # только user/assistant, мусор — мимо
            if not (isinstance(t, dict) and t.get("role") in ("user", "assistant")):
                continue
            content = t.get("content")
            if not (isinstance(content, str) and content.strip()):
                # H9 (раунд 2): DialogStore.turns отдаёт text — это тоже
                # валидная история, а не «мусор мимо»
                content = t.get("text")
            if isinstance(content, str) and content.strip():
                messages.append({"role": t["role"], "content": content})
        # КРУГ 36 (аудит 310): история — с потолком И ВНУТРИ клиента.
        # Вызывающие режут её render_messages'ом (Ф53/Ф79), но ask_json
        # принимал ЛЮБУЮ длину — бомба 8268 просто переехала из конфига
        # в клиент. Второй замок: старые ходы за пределами
        # HISTORY_BUDGET_TOKENS (по token_estimate, +2 на шаблон) —
        # первые на выход, минимум один ход живёт всегда
        budget = max(0, int(config.HISTORY_BUDGET_TOKENS))
        while len(messages) > 2 and sum(
                config.token_estimate(m.get("content", "")) + 2
                for m in messages[1:]) > budget:
            messages.pop(1)
        # Ф77: подвижный контекст хода (состояние+RAG) — служебным
        # блоком перед словами Создателя: до статичного префикса ему
        # нет дела, а чтение — живое, каждым ходом.
        user_msg = user_text
        ctx = (turn_context or "").strip()
        # КРУГ 41 (№481) — КОТЁЛ: хвост и система делят один бюджет.
        # Прежний кламп (круг 36) резал хвост слепо по TURN_CONTEXT_MAX_CHARS
        # даже когда система на диете и место есть; худший случай
        # 9168 держался на удаче. Живой потолок хвоста = котёл минус
        # живая система (в символах), кламп в [база, ABS]. Резать с
        # ГОЛОВЫ: свежее состояние дома и RAG — в конце блока, они и
        # остаются (заповеди — последние, круг 40 №464).
        if ctx:
            pot_chars = max(0, config.PROMPT_TAIL_POT_TOKENS - sys_tok) \
                * config.CHARS_PER_TOKEN_EST
            allowed = max(0, min(int(config.TURN_CONTEXT_ABS_MAX_CHARS),
                                 int(pot_chars)))
            if allowed <= 0:
                # система съела весь котёл — хвосту нет места вовсе
                # (в бою не бывает: build_system не пустил бы такую
                # систему; это честный крайний кламп для чужих вызовов)
                ctx = ""
            elif len(ctx) > allowed:
                ctx = ("[начало контекста дома обрезано бюджетом хода]\n"
                       + ctx[-allowed:])
            if ctx:
                user_msg = (ctx + "\n— конец служебного контекста —\n\n"
                            + user_text)
        messages.append({"role": "user", "content": user_msg})
        # КРУГ64 «ЗАКОН ДЫШИТ»: слова Создателя — честный пятый член
        # закона контекста (круг 41 считал их резервом только на
        # бумаге). Живой кламп: система + история + сообщение <=
        # контекст минус генерация и оверхед. Не влезло — режу
        # СЕРЕДИНУ сообщения с честной меткой (голова с контекстом
        # хода и хвост с последними словами Создателя выживают), а не
        # даю серверу молча съесть ЯДРО резкой (ADR-005).
        try:
            _room = (config.CONTEXT_TOKENS - config.GENERATION_BUDGET_TOKENS
                     - config.CHAT_OVERHEAD_TOKENS - sys_tok)
            for _m in messages[1:-1]:
                _room -= config.token_estimate(_m.get("content", "")) + 2
            _room -= 2
            if _room < 100:
                _room = 100
            _room_chars = _room * config.CHARS_PER_TOKEN_EST
            if len(user_msg) > _room_chars:
                _head = max(120, int(_room_chars * 0.62))
                _tail = max(80, _room_chars - _head - 120)
                user_msg = (user_msg[:_head].rstrip()
                            + "\n…(середина сообщения сокращена законом "
                              "контекста 0.3)…\n"
                            + user_msg[-_tail:].lstrip())
                messages[-1]["content"] = user_msg
        except Exception:
            pass   # кламп — броня закона, не орган дыхания: сбой не роняет ход
        attempts = max(1, retries)
        mood = mood_params()   # №9: характер — из доктрины Создателя
        best_cut = ""   # КРУГ64: лучший обрезок ответа (спасатель обрыва)
        # Ф186 «РЕЖИМЫ РЕЧИ» (круг 31): ЯВНЫЙ режим перекрывает характер
        # доктрины — голос Создателя сильнее настроения. Пустой dict
        # (точный режим) ничего не подмешивает — поведение прежнее.
        if sampling:
            mood = {**mood, **sampling}
        # СКОРОСТЬ v1 + КРУГ 36 (аудит 316): нижняя граница 1 — фикс M1
        # применён и здесь: max_tokens=0 больше не уезжает в запрос
        # пустотой (сервер вернул бы пустоту — и ретрай сжигал ход)
        first_cap = (config.GENERATION_BUDGET_TOKENS if max_tokens is None
                     else max(1, min(int(max_tokens),
                                     config.GENERATION_BUDGET_TOKENS)))
        for i in range(attempts):
            payload = {
                "messages": messages,
                "temperature": mood.get("temperature", DEFAULT_TEMPERATURE),
                "max_tokens": (first_cap if i == 0
                               else config.GENERATION_BUDGET_TOKENS),
                "response_format": {"type": "json_object"},
            }
            # фикс сэмплинга Qwen3 без мышления (§15): top_p 0.8 —
            # характер доктрины может перекрыть своим
            payload["top_p"] = mood.get("top_p", DEFAULT_TOP_P)
            _kill_thinking(payload)
            t0 = time.time()
            self.last_usage = {}   # КРУГ 36: чужой расход не прикидывается
                                   # расходом этого хода на пути ошибки
            try:
                if on_text is not None:
                    data = self._post_stream("/v1/chat/completions", payload,
                                             on_text)
                else:
                    data = self._post("/v1/chat/completions", payload)
            except BrainError as e:
                # КРУГ 36 (аудит 312–314): фоллбэк №37 подключён там, где
                # ему место, — МОЗГ УПАЛ (транспорт), а не «ответил
                # браком»: живой мозг с плохой JSON-дисциплиной лечится
                # ретраем, мёртвый — запасным провайдером. Фоллбэк —
                # С ЯДРОМ Марфы (голос чужой модели без ядра — нарушение
                # «доктрина нерушима») и В БРОНЕ: падение самого фоллбэка
                # — честный диагноз «запасной тоже споткнулся», а не
                # маска «мозг недоступен» (врал о том, кто сломался).
                # Включает фоллбэк только закон дома FALLBACK_ENABLED —
                # доктрина «наружу ничего» важнее доступности.
                fb = getattr(self, "fallback", None)
                if fb is not None and config.FALLBACK_ENABLED:
                    try:
                        if fb.available():
                            _log_brain_call("fallback", "", "", None,
                                            time.time() - t0, True, None)
                            return {"answer": fb.ask(
                                self._fallback_preamble()
                                + "\n\n" + (user_text or "")),
                                "source": "fallback"}
                    except Exception as fe:
                        raise BrainError(
                            "мозг недоступен (%s), запасной тоже "
                            "споткнулся: %s — скажи архитектору"
                            % (e, fe))
                raise
            raw_full = _extract_content(data)
            raw = _strip_think(raw_full)
            self.last_raw = raw            # Ф81: улика — до разбора и ретрая
            fr = _finish_reason(data)   # КРУГ64: length — обрезан, не бракован
            usage = data.get("usage")
            if isinstance(usage, dict):
                self.last_usage = {
                    "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                    "completion_tokens": int(usage.get("completion_tokens") or 0),
                }
            try:
                out = json.loads(raw)
                if isinstance(out, dict):
                    _log_brain_call("ask_json", raw_full, raw, usage,
                                    time.time() - t0, True, out)
                    return out
            except (json.JSONDecodeError, TypeError):
                pass
            # брак: укор и повтор тем же разговором; журнал уже записал
            # попытку с меткой «не-json» — «хвост brain не-json» покажет
            # КРУГ 41 (№481) — РЕТРАЙ ТОЖЕ ЧЛЕН ЗАКОНА: плохой ответ
            # (до бюджета генерации) + укор едили СВЕРХ исходных
            # сообщений, и повтор уходил за 8192 в слепую урезку
            # сервера (ADR-005: та самая молчаливая резка ЯДРА).
            # История платит: режем СТАРЫЕ ходы, пока ретрай не влез в
            # закон (контекст минус генерация и оверхед); не хватило
            # истории — цитату плохого ответа честно режем головой и
            # хвостом (для починки JSON нужны края, середина — балласт).
            _log_brain_call("ask_json", raw_full, raw, usage,
                            time.time() - t0, False, None)
            # КРУГ64 «СПАСАТЕЛЬ ОБРЫВА»: ответ, обрезанный по бюджету
            # (length), — не мусор: недописанную строку «answer» достану
            # из обломков и отдам Создателю после последней попытки
            # вместо пустого «не дал валидный JSON» — минута живого
            # письма не летит в корзину, диалог не умирает
            if fr == "length":
                _cut = _salvage_cut_answer(raw)
                if _cut and len(_cut) > len(best_cut):
                    best_cut = _cut
            messages = messages + [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": (
                    "Твой прошлый ответ не был валидным JSON. "
                    "Ответь ещё раз строго валидным JSON, без текста вокруг.")},
            ]
            retry_room = (config.CONTEXT_TOKENS
                          - config.GENERATION_BUDGET_TOKENS
                          - config.CHAT_OVERHEAD_TOKENS)
            # режем только ИСТОРИЮ: последние три сообщения (вопрос,
            # плохой ответ, укор) и система неприкосновенны
            while len(messages) > 4 and sum(
                    config.token_estimate(m.get("content", "")) + 2
                    for m in messages) > retry_room:
                messages.pop(1)   # старейший ход истории
            if sum(config.token_estimate(m.get("content", "")) + 2
                   for m in messages) > retry_room and len(raw) > 120:
                head = raw[:60].rsplit(" ", 1)[0]
                tail = raw[-60:].split(" ", 1)[-1]
                messages[-2]["content"] = (
                    head + " …(середина плохого ответа сокращена бюджетом "
                    "ретрая)… " + tail)
        # все попытки дали брак: живой мозг с плохой дисциплиной — ретрай
        # выше был его лекарством; фоллбэк №37 включается только когда
        # мозг УПАЛ (см. except BrainError выше) — не когда он болтает
        # не-JSON (аудит 312: прежний триггер враил о болезни)
        # КРУГ64 «СПАСАТЕЛЬ ОБРЫВА»: попытки кончились браком, но среди
        # него был ответ, обрезанный ПО БЮДЖЕТУ ПЕЧАТИ (length), — его
        # спасённый текст едет Создателю с честной меткой обрыва и
        # путём лечения («продолжи»). Диалог не умирает на «Ошибка».
        if best_cut:
            _log_brain_call("ask_json+спасатель", raw_full="", stripped="",
                            usage=self.last_usage, secs=0.0, ok=True,
                            decision={"answer": best_cut + BRAIN_CUT_NOTE,
                                      "обрезан": True})
            return {"answer": best_cut + BRAIN_CUT_NOTE,
                    "action": None, "обрезан": True}
        raise BrainError("мозг не дал валидный JSON за " + str(attempts) + " попыток")

    # ---------- фоллбэк №37: ядро Марфы с запасным провайдером ----------

    _FALLBACK_CORE = (
        "Ты — Марфа, домашний ИИ-организм в доме Создателя Ильи. "
        "Отвечай по-русски, коротко и по-домашнему, от первого лица "
        "женского рода. Это запасной канал: основной мозг дома сейчас "
        "недоступен, но ты всё равно Марфа, а не чужой ассистент."
    )

    def _fallback_preamble(self) -> str:
        """Ядро Марфы для запасного провайдера (аудит 313): фоллбэк
        без ядра отвечал бы голосом чужой модели — нарушение «доктрина
        нерушима» в чистом виде. Шов для тестов."""
        return self._FALLBACK_CORE

    # ---------- usage ----------

    @staticmethod
    def usage_tokens(raw: dict) -> int:
        """Честный расход токенов из сырого ответа llama-server."""
        usage = (raw or {}).get("usage") or {}
        try:
            return int(usage.get("completion_tokens", 0))
        except (TypeError, ValueError):
            return 0
