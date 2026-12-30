# -*- coding: utf-8 -*-
"""
МАРФА — ремонт круг 64 «ДОДЕЛАЙ ОТВЕТ» (24.12.2026)
Файл: marfa_repair_18.py  (18 + 46 = круг 64)

ЖАЛОБА СОЗДАТЕЛЯ: «Марфа недоделывает, она пишет минуту и прекращает
диалог в чате».

РАЗБОР ПО СЛЕДАМ КОДА (не угадывание — чтение органов):

  1) «ПИШЕТ МИНУТУ» — это закон дома: первый мозговой заход в чате
     живёт на BRAIN_ANSWER_TOKENS = 320 ток (СКОРОСТЬ v1). Мозг на CPU
     печатает ~6 ток/с — 320 ток ≈ минута живого письма в превью.

  2) «И ПРЕКРАЩАЕТ ДИАЛОГ» — что случается, когда ответ содержательнее
     320 ток (протокол, план, подробный разбор): генерация рвётся
     ПОСЕРЕДИНЕ строки (finish_reason=length), JSON не парсится,
     ask_json делает один ретрай с полным бюджетом 768 — и если ответ
     длиннее и его, ход умирает на честном, но пустом
     «Ошибка: мозг не дал валидный JSON за 2 попытки». Минута живого
     письма летит в корзину ЦЕЛИКОМ, диалог обрывается. Марфа
     «недоделывает» — слово в слово.

  3) «ПРОТОКОЛ ОБРЕЗАЛСЯ КОНТЕКСТОМ» (её собственные слова в чате):
     длинная реплика Создателя гибла ДО мозга тремя путями:
       - история (Ф53) резала сверхбюджетный ход до ПЕРВОЙ ФРАЗЫ
         (100 символов) — от протокола оставался заголовок;
       - живой ход длиннее окна сервера (-c 8192) — llama-server
         молча съедал ЯДРО резкой (ADR-005), слова Создателя без
         клампа — пятый член закона контекста жил только на бумаге
         круга 41;
       - сохранить документ через write_file — значит везти ВЕСЬ текст
         внутри JSON — снова обрезка 320/768, файл не пишется.

ЛЕКАРСТВА КРУГА (три хирургии + якорь старого теста):

  ХИРУРГИЯ 1 «СПАСАТЕЛЬ ОБРЫВА» (core/brain.py): ответ, обрезанный по
  бюджету (finish_reason=length), — не мусор. ask_json достаёт
  недописанную строку «answer» из обломков JSON и после последней
  попытки отдаёт её Создателю с честной меткой обрыва и путём лечения:
  «скажи «продолжи» — продолжу ровно с места обрыва». Диалог больше не
  умирает на «Ошибка» — минута письма доезжает до адресата. Мусор
  (не-обрыв) остаётся мусором — честный BrainError как прежде.

  ХИРУРГИЯ 2 «ДОКУМЕНТ ЦЕЛИКОМ» (core/agent.py): реплика длиннее 3000
  символов сохраняется домом ЦЕЛИКОМ на полку data/inbox/ (слова
  Создателя — душа: файл атомарный, полный, навсегда), а мозг получает
  честную справку в резерве слов (закон 0.3): путь, размер, начало и
  конец документа + новый инструмент save_document — кладёт документ
  в файл дома ЦЕЛИКОМ: содержимое едет ФАЙЛОМ, не JSON'ом, без минуты
  пересказа и без обрезки. Источник — только полка data/inbox/, цель
  проверяет страж.

  ХИРУРГИЯ 3 «ЧЕСТНАЯ ИСТОРИЯ» (core/dialog.py): сверхбюджетный ход в
  истории живёт ГОЛОВОЙ И ХВОСТОМ с честным «…» посередине (диета Ф53
  цел — бюджет соблюдён), а не «первой фразой» в 100 символов: хвост
  реплики Создателя («…сохрани в data/marfa_procedures.md») выживает.

  УДОБСТВО 1 «ЖИВОЙ ЧЕРНОВИК БЕЗ СКАФАНДРА» (core/brain.py): превью
  стрима больше не показывает «{"answer": "…» — Создатель читает слова
  Марфы, а при обрыве видит замершие слова, не замерший JSON.

  УДОБСТВО 2 «ЗАКОН ДЫШИТ» (core/brain.py, ask_json): слова Создателя —
  честный пятый член закона контекста с ЖИВЫМ КЛАМПОМ: не влезли —
  режется СЕРЕДИНУ сообщения с честной меткой (голова с контекстом
  хода и хвост с последними словами выживают), серверу больше не
  дают молча съесть ЯДРО.

  ЯКОРЬ ТЕСТА (tests/test_brain.py): старый якорь превью требовал
  сырой JSON в эфире — круг 64 переводит его на новый закон (слова,
  не скафандр), как круг 60 переписывал выдуманные крючки.

Броня Ф75-2 как в кругах 60-63: музейная полка «до_операции» + manifest,
синтаксис-контроль после вживления, повторный прогон безвреден (маркер
КРУГ64), BOM и концы строк сохраняю, таймаут батареи — не красный
(закон круга 59). Живые службы не трогаю; правки оживут после
перезапуска.

Режимы:
  python marfa_repair_18.py               — лечение (по умолчанию C:\\Marfa)
  python marfa_repair_18.py --rollback-64 — честный откат круга 64
"""
import ast
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

DOM = Path(__file__).resolve().parent
PY = sys.executable
LOGS = DOM / "logs"
KRUG = 64
MARK = "КРУГ64"

LOG = LOGS / ("k64_repair_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".log")
_LINES = []
RED = []


def log(msg=""):
    print(msg)
    _LINES.append(msg)


def ok(msg):
    log("OK  " + msg)


def bad(msg):
    log("!!  " + msg)
    RED.append(msg)


def flush_log():
    try:
        LOGS.mkdir(parents=True, exist_ok=True)
        LOG.write_text("\n".join(_LINES) + "\n", encoding="utf-8")
    except Exception as e:
        print("!! лог не записан: " + repr(e))


def run(cmd, timeout=600):
    env = dict(os.environ)
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        p = subprocess.run(cmd, cwd=str(DOM), env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "таймаут: команда не успела за " + str(timeout) + " с"
    out = ((p.stdout or "") + (p.stderr or "")).strip()
    return p.returncode, out


def tail(out, n=3, limit=400):
    if not out:
        return "без вывода"
    lines = [ln for ln in out.splitlines() if ln.strip()]
    return " | ".join(lines[-n:])[-limit:]


def читать(путь):
    """Текст файла с сохранением BOM и конца строк (если были)."""
    б = путь.read_bytes()
    bom = б.startswith(b"\xef\xbb\xbf")
    текст = б.decode("utf-8-sig")
    crlf = "\r\n" in текст
    if crlf:
        текст = текст.replace("\r\n", "\n")
    return текст, bom, crlf


def писать(путь, текст, bom=False, crlf=False):
    путь.parent.mkdir(parents=True, exist_ok=True)
    if crlf:
        текст = текст.replace("\n", "\r\n")
    пре = b"\xef\xbb\xbf" if bom else b""
    путь.write_bytes(пре + текст.encode("utf-8"))


def музей_имя(отн):
    """core/tasks.py -> core__tasks.py (закон имён Ф75-2)."""
    return str(отн).replace("\\", "/").replace("/", "__")


def следующий_патч():
    корень = DOM / "data" / "patches"
    номера = []
    try:
        for п in корень.iterdir():
            if п.is_dir() and п.name.isdigit():
                номера.append(int(п.name))
    except Exception:
        pass
    return (max(номера) if номера else 0) + 1


# --------------------------------------------------------------------------
# ХИРУРГИЯ 1+УДОБСТВА — core/brain.py
# --------------------------------------------------------------------------

# --- B1: блок помощников круга перед is_refusal ---
B1_OLD = '''def is_refusal(err_text: str) -> bool:'''

B1_NEW = '''# ---------------------------------------------------------------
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
    "\\n\\n…(не дописала: ответ оказался длиннее бюджета печати и "
    "оборвался. Скажи «продолжи» — продолжу ровно с места обрыва, "
    "не пересказывая.)"
)

_SALVAGE_KEYS = ("answer", "text", "ответ", "reply")
_PREVIEW_HEAD_RE = re.compile(r'"(?:answer|text|ответ|reply)"\\s*:\\s*"')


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
        m = re.match(r'\\s*:\\s*"', s[i + len(key) + 2:])
        if not m:
            continue
        chunk = s[i + len(key) + 2 + m.end():]
        out = []
        k = 0
        while k < len(chunk):
            ch = chunk[k]
            if ch == '"' and (k == 0 or chunk[k - 1] != "\\\\"):
                break      # значение закрылось — дальше резали хвост JSON
            if ch == "\\\\" and k + 1 < len(chunk):
                out.append({"n": "\\n", "t": "\\t", "r": "\\r",
                            '"': '"', "\\\\": "\\\\", "/": "/"}.get(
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
             best.rfind(".\\n"), best.rfind("…"))
    if 0 <= cut < len(best) - 1 and len(best) - cut <= 160:
        best = best[:cut + 1].rstrip()
    return best


def is_refusal(err_text: str) -> bool:'''

# --- B2: инициализация спасателя перед циклом попыток ---
B2_OLD = '''        attempts = max(1, retries)
        mood = mood_params()   # №9: характер — из доктрины Создателя'''

B2_NEW = '''        attempts = max(1, retries)
        mood = mood_params()   # №9: характер — из доктрины Создателя
        best_cut = ""   # КРУГ64: лучший обрезок ответа (спасатель обрыва)'''

# --- B3: причина конца генерации — рядом с уликой ---
B3_OLD = '''            self.last_raw = raw            # Ф81: улика — до разбора и ретрая'''

B3_NEW = '''            self.last_raw = raw            # Ф81: улика — до разбора и ретрая
            fr = _finish_reason(data)   # КРУГ64: length — обрезан, не бракован'''

# --- B4: учёт спасательного кандидата в точке брака ---
B4_OLD = '''            _log_brain_call("ask_json", raw_full, raw, usage,
                            time.time() - t0, False, None)
            messages = messages + ['''

B4_NEW = '''            _log_brain_call("ask_json", raw_full, raw, usage,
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
            messages = messages + ['''

# --- B5: спасение вместо пустой ошибки после всех попыток ---
B5_OLD = '''        raise BrainError("мозг не дал валидный JSON за " + str(attempts) + " попыток")'''

B5_NEW = '''        # КРУГ64 «СПАСАТЕЛЬ ОБРЫВА»: попытки кончились браком, но среди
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
        raise BrainError("мозг не дал валидный JSON за " + str(attempts) + " попыток")'''

# --- B6/B7/B8: превью без JSON-скафандра ---
B6_OLD = '''on_text("".join(chunks))'''
B6_NEW = '''on_text(_preview_clean("".join(chunks)))'''

B7_OLD = '''on_text(final)     # хвост, не успевший к троттлю'''
B7_NEW = '''on_text(_preview_clean(final))   # КРУГ64: слова, не JSON-скафандр'''

B8_OLD = '''on_text(content)'''
B8_NEW = '''on_text(_preview_clean(content))'''

# --- B9: живой кламп пятого члена закона (слова Создателя) ---
B9_OLD = '''        messages.append({"role": "user", "content": user_msg})'''

B9_NEW = '''        messages.append({"role": "user", "content": user_msg})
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
                            + "\\n…(середина сообщения сокращена законом "
                              "контекста 0.3)…\\n"
                            + user_msg[-_tail:].lstrip())
                messages[-1]["content"] = user_msg
        except Exception:
            pass   # кламп — броня закона, не орган дыхания: сбой не роняет ход'''


# --------------------------------------------------------------------------
# ХИРУРГИЯ 2 — core/agent.py: документ целиком + save_document + кэш
# --------------------------------------------------------------------------

# --- A1: крючок в handle — до калитки и рефлексов ---
A1_OLD = '''        _t0 = time.time()
        # Ф160: источник хода знают рефлексы (не мозг): голос или печать
        self._turn_voice = bool(voice)
        self._turn_text = str(user_text or "")'''

A1_NEW = '''        _t0 = time.time()
        # Ф160: источник хода знают рефлексы (не мозг): голос или печать
        self._turn_voice = bool(voice)
        # КРУГ64 «ДОКУМЕНТ ЦЕЛИКОМ»: длинная реплика (протокол, статья)
        # сохраняется домом в data/inbox/ ДО калитки и рефлексов: закон
        # контекста больше не режет её молча — мозг получает путь,
        # размер и честную справку. Слова Создателя — душа: файл
        # атомарный, полный, навсегда.
        user_text = self._turn_document_fit(user_text)
        self._turn_text = str(user_text or "")'''

# --- A2: орган круга — метод + порог, вставляю перед _act ---
A2_OLD = '''    def _act(self, action: dict) -> Reply:'''

A2_NEW = '''    # ---------- КРУГ64 «ДОКУМЕНТ ЦЕЛИКОМ»: длинная реплика — файл, не контекст ----------

    _K64_LONG_DOC_CHARS = 3000   # порог: обычный чат короче в разы

    def _turn_document_fit(self, user_text: str) -> str:
        """Длинная реплика Создателя (протокол, статья, лог) больше не
        едет в мозг целиком и не умирает в молчаливой резке: прежде
        история резала её до «первой фразы» (диалог, Ф53), а живой ход
        сверх окна сервера молча съедал ЯДРО (ADR-005) — Марфа честно
        говорила «протокол обрезался контекстом» и недоделывала дело.
        Теперь дом сохраняет текст ЦЕЛИКОМ на полку data/inbox/
        (атомарно: tmp + replace), а мозгу достаётся честная справка в
        резерве слов (закон 0.3): путь, размер, начало и конец
        документа + инструмент save_document. Короткие реплики не
        трогаю вовсе — живой чат не должен знать о законе контекста.
        """
        self._turn_document = ""
        text = str(user_text or "")
        if len(text) <= self._K64_LONG_DOC_CHARS:
            return text
        try:
            полка = config.DATA_DIR / "inbox"
            полка.mkdir(parents=True, exist_ok=True)
            имя = "документ_" + time.strftime("%Y%m%d_%H%M%S") + ".txt"
            путь = полка / имя
            тмп = путь.with_suffix(".tmp")
            тмп.write_text(text, encoding="utf-8")
            тмп.replace(путь)
        except Exception as e:
            _lesson("документ-не-сохранён", "%s: %s" % (type(e).__name__, e))
            return text          # полка не открылась — едем как раньше
        self._turn_document = "data/inbox/" + имя
        cap = max(300, int(config.USER_TEXT_RESERVE_TOKENS
                          * config.CHARS_PER_TOKEN_EST))
        справка = ("[Создатель принёс длинный документ: %d символов. Дом "
                   "сохранил его ЦЕЛИКОМ: data/inbox/%s. Положить в файл "
                   "дома — инструмент save_document: args.source="
                   "\\"data/inbox/%s\\", args.path=\\"куда\\". Прочитать "
                   "кусок — read_file. НЕ перепечатывай документ в ответ "
                   "или в write_file: он длиннее бюджета печати и "
                   "обрежется.]"
                   % (len(text), имя, имя))
        rest = max(120, cap - len(справка) - 100)
        head = int(rest * 0.6)
        tail = rest - head
        return (справка
                + "\\nНачало документа: «" + text[:head].rstrip() + "»"
                + "\\n…(середина сокращена — документ целиком на полке "
                  "data/inbox/)…\\n"
                + "Конец документа: «" + text[-tail:].lstrip() + "»")

    def _act(self, action: dict) -> Reply:'''

# --- A3: инструмент save_document — рядом с write_file/read_file ---
A3_OLD = '''            if tool == "read_file":
                return Reply(hands.read_file(_s("path")),
                             "brain", "read_file")'''

A3_NEW = '''            if tool == "read_file":
                return Reply(hands.read_file(_s("path")),
                             "brain", "read_file")
            if tool == "save_document":
                # КРУГ64 «ДОКУМЕНТ ЦЕЛИКОМ»: положить сохранённый домом
                # длинный документ в файл ЦЕЛИКОМ: содержимое едет
                # ФАЙЛОМ, не JSON'ом — минута живой печати не тратится
                # на пересказ и не обрезается бюджетом ответа.
                # Источник — только полка data/inbox/ (дом сам её
                # писал), цель проверяет страж (зона и секреты).
                источник = (_pick("source", "источник", "откуда")
                            or str(getattr(self, "_turn_document", "") or ""))
                куда = _pick("path", "куда", "файл", "target", "to")
                if not куда:
                    return Reply("куда положить документ? дай путь в "
                                 "args.path"
                                 + (" — источник знаю: " + источник
                                    if источник else ""),
                                 "brain", "save_document")
                if not источник:
                    return Reply("какой документ? В этом ходе длинных "
                                 "реплик не было — дай args.source",
                                 "brain", "save_document")
                try:
                    полка = (config.DATA_DIR / "inbox").resolve()
                    кандидат = (полка / Path(источник).name).resolve()
                    if кандидат.parent != полка or not кандидат.is_file():
                        raise ValueError(
                            "на полке data/inbox нет документа «%s»"
                            % Path(источник).name)
                    тело = кандидат.read_text(encoding="utf-8",
                                             errors="replace")
                except Exception as e:
                    return Reply("не смогла прочитать документ: %s: %s"
                                 % (type(e).__name__, e),
                                 "brain", "save_document")
                if len(тело.encode("utf-8")) > hands.MAX_WRITE_BYTES:
                    return Reply("документ длиннее потолка записи руками "
                                 "(%d байт) — скажи, разобью на части"
                                 % hands.MAX_WRITE_BYTES,
                                 "brain", "save_document")
                итог = hands.write_file(куда, тело)
                return Reply(итог + " — из документа %s (%d символов, "
                             "целиком)" % (Path(источник).name, len(тело)),
                             "brain", "save_document")'''

# --- A4: обрезанный ответ не консервируется в память ответов ---
A4_OLD = '''        try:
            if _cache_key:
                answercache.store(_cache_key, ans)'''

A4_NEW = '''        try:
            # КРУГ64: обрезанный ответ — не воспоминание: «продолжи»
            # долечивает обрыв, а кэш законсервировал бы его навсегда
            if _cache_key and not (isinstance(decision, dict)
                                   and decision.get("обрезан")):
                answercache.store(_cache_key, ans)'''


# --------------------------------------------------------------------------
# ХИРУРГИЯ 3 — core/dialog.py: сверхбюджетный ход — головой и хвостом
# --------------------------------------------------------------------------

# --- D1: помощник перед классом ---
D1_OLD = '''class DialogStore:'''

D1_NEW = '''def _cap_head_tail(text: str, budget_tokens: int) -> str:
    """КРУГ64 «ЧЕСТНАЯ ИСТОРИЯ»: сверхдлинный ход — в бюджете ГОЛОВОЙ И
    ХВОСТОМ с честным «…» посередине (границы слов). Прежняя выжимка
    «первой фразой» (100 симв) стирала протокол Создателя до заголовка
    и теряла хвост с просьбой; целиком — нарушение диеты Ф53. Голова и
    хвост — с двух концов смысл живёт, бюджет — цел."""
    limit = budget_tokens * config.CHARS_PER_TOKEN_EST
    s = (text or "").strip()
    if len(s) <= limit:
        return s
    head = max(50, int(limit * 0.6))
    tail = max(30, limit - head - 60)
    начало = s[:head].rsplit(" ", 1)[0].rstrip(" ,;:")
    конец = s[-tail:].split(" ", 1)[-1].lstrip(" ,;:")
    метка = "…(середина хода сокращена бюджетом истории)…"
    return начало + "\\n" + метка + "\\n" + конец


class DialogStore:'''

# --- D2: сама ветка сверхбюджетного хода ---
D2_OLD = '''            if not tail and need > budget:
                # крайний случай: даже новейший ход длиннее всего бюджета —
                # честная выжимка фразы, не пустота и не обрубок посередине слова
                return [{"role": t["role"],
                         "content": _cap_words(_first_sentence(_turn_view(t)), budget)}]'''

D2_NEW = '''            if not tail and need > budget:
                # крайний случай: даже новейший ход длиннее всего бюджета.
                # КРУГ64 «ЧЕСТНАЯ ИСТОРИЯ»: прежняя выжимка «первой
                # фразой» (100 симв) стирала протокол Создателя до
                # заголовка — Марфа видела начало и теряла хвост с
                # просьбой («…сохрани в…»). Теперь ход живёт в бюджете
                # ГОЛОВОЙ И ХВОСТОМ с честным «…» посередине: диета Ф53
                # цел (бюджет соблюдён), смысл — с двух концов. Целиком
                # документ всё равно живёт в data/inbox/ (круг 64,
                # агент) и в архиве файла сессии.
                return [{"role": t["role"],
                         "content": _cap_head_tail(_turn_view(t), budget)}]'''


# --------------------------------------------------------------------------
# ХИРУРГИЯ 4 — tests/test_brain.py: якорь старого превью переводится
# на новый закон (круг 60 так же переписывал выдуманные крючки)
# --------------------------------------------------------------------------

T1_OLD = """    assert seen and seen[-1] == '{"answer": "ответ рождается"}'"""

T1_NEW = """    # КРУГ64 «ЖИВОЙ ЧЕРНОВИК БЕЗ СКАФАНДРА»: превью несёт слова Марфы,
    # а не сырой JSON — Создатель читает текст, обрыв виден словами
    assert seen and seen[-1] == 'ответ рождается'"""


# --------------------------------------------------------------------------
# ЗОЛОТОЙ ЯКОРЬ КРУГА — tests/test_dodelai_otvet_k64.py
# --------------------------------------------------------------------------

ТЕСТ_КРУГА = '''# -*- coding: utf-8 -*-
"""МАРФА — золотой якорь круга 64 «ДОДЕЛАЙ ОТВЕТ» (24.12.2026).

Жалоба Создателя: «марфа недоделывает, она пишет минуту и прекращает
диалог в чате». Круг лечит три корня:
  1) СПАСАТЕЛЬ ОБРЫВА (brain): ответ, обрезанный по бюджету печати
     (finish_reason=length), больше не умирает на «мозг не дал
     валидный JSON за 2 попытки» — недописанная строка «answer»
     спасается и едет Создателю с честной меткой («скажи „продолжи“»);
  2) ДОКУМЕНТ ЦЕЛИКОМ (agent): длинная реплика Создателя сохраняется
     домом в data/inbox/ и доезжает до мозга честной справкой (путь,
     размер, начало и конец); инструмент save_document кладёт документ
     в файл ЦЕЛИКОМ — без минуты пересказа и без обрезки;
  3) ЧЕСТНАЯ ИСТОРИЯ (dialog): сверхбюджетный ход в истории живёт
     головой и хвостом с честным «…», а не «первой фразой» в 100 симв.
Плюс: живой черновик без JSON-скафандра и живой кламп пятого члена
закона контекста (слова Создателя).
"""
from pathlib import Path

import pytest

import core.agent as agent_module
import core.brain as brain_module
import core.dialog as dialog_module
from core import config
from core.agent import Agent
from core.brain import (BrainClient, BrainError, BRAIN_CUT_NOTE,
                        _finish_reason, _preview_clean,
                        _salvage_cut_answer)
from core.dialog import DialogStore


def _обрезанный_мозг(тело):
    """Фальшивый мозг: всегда возвращает JSON, обрезанный по length."""
    мозг = BrainClient(brain_url="")

    def _post(path, payload):
        return {"choices": [{"message": {"role": "assistant",
                                         "content": тело},
                             "finish_reason": "length"}],
                "usage": {"prompt_tokens": 100,
                          "completion_tokens": 320}}
    мозг._post = _post
    return мозг


# ---------- 1: спасатель обрыва ----------

def test_спасатель_обрыва_диалог_не_умирает():
    """Минута письма не летит в корзину: обрезанный ответ доезжает."""
    мозг = _обрезанный_мозг(
        '{"answer": "Создатель, я прочитала протокол и уже проверила '
        'файл: первая часть совпадает, хвост надо дописать')
    out = мозг.ask_json("сохрани протокол")
    assert isinstance(out, dict)
    assert out.get("обрезан") is True
    assert "прочитала протокол" in (out.get("answer") or "")
    assert "продолжи" in out["answer"]        # путь лечения — в метке
    assert out.get("action") is None          # действие не выдумываем


def test_мусор_не_спасается_и_не_выдаёт_себя_за_ответ():
    """Не всякий брак — обрыв: честный BrainError остаётся честным."""
    мозг = BrainClient(brain_url="")

    def _post(path, payload):
        return {"choices": [{"message": {"role": "assistant",
                                         "content": "просто текст без JSON"},
                             "finish_reason": "stop"}]}
    мозг._post = _post
    with pytest.raises(BrainError):
        мозг.ask_json("проверь")


def test_юнит_спасателя():
    assert _salvage_cut_answer(
        '{"answer": "Привет, Создатель') == "Привет, Создатель"
    assert _salvage_cut_answer('{"action": {"tool": "write_fi') == ""
    a = _salvage_cut_answer(
        '{"answer": "весь ответ целиком", "action": {"tool": "wr')
    assert a == "весь ответ целиком"    # ответ закрылся — резали хвост
    assert _salvage_cut_answer("мусор без скобки") == ""
    assert _salvage_cut_answer('{"ответ": "русский ключ') == "русский ключ"


def test_метка_обрыва_говорит_путь_лечения():
    assert "продолжи" in BRAIN_CUT_NOTE


# ---------- 2: живой черновик без скафандра ----------

def test_превью_без_json_скафандра():
    assert _preview_clean('{"answer": "Привет, как дела?') \\
        == "Привет, как дела?"
    assert _preview_clean('{"answer": "весь ответ"}') == "весь ответ"
    assert _preview_clean("Обычный текст без JSON") == "Обычный текст без JSON"
    assert _preview_clean("") == ""


def test_finish_reason_честен():
    assert _finish_reason(
        {"choices": [{"finish_reason": "length"}]}) == "length"
    assert _finish_reason({"choices": [{}]}) == ""
    assert _finish_reason({}) == ""
    assert _finish_reason("мусор") == ""


# ---------- 3: документ целиком ----------

def test_документ_целиком_в_файл_а_не_в_контекст(tmp_path):
    было = config.DATA_DIR
    config.DATA_DIR = tmp_path
    try:
        агент = Agent.__new__(Agent)
        длинный = ("МАРФА — ПРОТОКОЛ СИНХРОНИЗАЦИИ v1.15\\n"
                   + "пункт номер один. " * 400)
        справка = агент._turn_document_fit(длинный)
        assert "data/inbox/" in справка
        assert "save_document" in справка
        assert len(справка) <= 1000      # резерв слов (закон 0.3) дышит
        файлы = list((tmp_path / "inbox").glob("документ_*.txt"))
        assert len(файлы) == 1
        assert файлы[0].read_text(encoding="utf-8") == длинный   # ЦЕЛИКОМ
        assert агент._turn_document == "data/inbox/" + файлы[0].name
        # короткая реплика не тронута — живой чат не знает о законе
        assert агент._turn_document_fit("привет") == "привет"
        assert агент._turn_document == ""
    finally:
        config.DATA_DIR = было


def test_save_document_кладёт_целиком(tmp_path):
    было = config.DATA_DIR
    цель = Path(config.HOME_DIR) / "data" / "k64_тест_копия.md"
    try:
        агент = Agent.__new__(Agent)
        config.DATA_DIR = tmp_path
        тело = "МАРФА — ПРОТОКОЛ v1.15\\n" + "раз. " * 900
        агент._turn_document_fit(тело)
        ответ = агент._act({"tool": "save_document",
                            "args": {"path": "data/k64_тест_копия.md"}})
        assert "записано" in ответ.text
        assert "целиком" in ответ.text
        # ЦЕЛИКОМ, не обрезок в 320 токенов:
        assert цель.read_text(encoding="utf-8") == тело
    finally:
        config.DATA_DIR = было
        try:
            цель.unlink(missing_ok=True)
        except Exception:
            pass


def test_save_document_без_пути_говорит_честно():
    агент = Agent.__new__(Agent)
    агент._turn_document = "data/inbox/документ_x.txt"
    ответ = агент._act({"tool": "save_document", "args": {}})
    assert "args.path" in ответ.text


def test_save_document_чужой_источник_не_читается(tmp_path):
    """Полка data/inbox — единственный источник: выход за полку — отказ."""
    было = config.DATA_DIR
    config.DATA_DIR = tmp_path
    try:
        агент = Agent.__new__(Agent)
        агент._turn_document = ""
        ответ = агент._act({"tool": "save_document",
                            "args": {"source": "core/agent.py",
                                     "path": "data/k64_тест_2.md"}})
        assert "не смогла прочитать" in ответ.text
        assert not (Path(config.HOME_DIR) / "data" / "k64_тест_2.md").exists()
    finally:
        config.DATA_DIR = было


# ---------- 4: честная история ----------

def test_история_сверхбюджетного_хода_головой_и_хвостом():
    длинный = ("А" * 400) + " СЕРЕДИНА " + ("Б" * 4600)
    ходы = [{"role": "user", "text": длинный}]
    сообщения = DialogStore.render_messages(ходы, budget=1000)
    assert len(сообщения) == 1
    текст = сообщения[0]["content"]
    assert "середина хода сокращена" in текст
    assert текст.lstrip().startswith("А" * 50)      # голова жива
    assert текст.rstrip().endswith("Б" * 50)        # хвост с просьбой жив
    assert config.token_estimate(текст) <= 1100     # диета Ф53 цел (+метка)


# ---------- 5: закон дышит — слова Создателя клампятся ----------

def test_закон_дышит_слова_создателя_клампятся():
    мозг = BrainClient(brain_url="")
    увидели = []

    def _post(path, payload):
        увидели.append(payload)
        return {"choices": [{"message": {
            "role": "assistant",
            "content": "{\\"answer\\": \\"ок\\"}"},
            "finish_reason": "stop"}]}
    мозг._post = _post
    длинный = "в" * 12000
    out = мозг.ask_json(длинный,
                        history=[{"role": "user", "content": "и" * 3000},
                                 {"role": "assistant", "content": "ы" * 3000}])
    assert out == {"answer": "ок"}
    последнее = увидели[-1]["messages"][-1]["content"]
    assert "середина сообщения сокращена законом" in последнее
    assert len(последнее) < 12000


# ---------- 6: швы круга в файлах дома (и идемпотентность) ----------

def test_швы_круга_64_в_файлах_дома():
    корень = Path(brain_module.__file__).resolve().parent.parent
    мозг = (корень / "core" / "brain.py").read_text(encoding="utf-8-sig")
    агент = (корень / "core" / "agent.py").read_text(encoding="utf-8-sig")
    диалог = (корень / "core" / "dialog.py").read_text(encoding="utf-8-sig")
    assert "КРУГ64" in мозг and "BRAIN_CUT_NOTE" in мозг
    assert "_salvage_cut_answer" in мозг
    assert "_preview_clean" in мозг
    assert "_turn_document_fit(user_text)" in агент
    assert "save_document" in агент
    assert 'decision.get("обрезан")' in агент   # обрезок не в кэш ответов
    assert "_cap_head_tail" in диалог
    assert "середина сообщения сокращена законом" in мозг
'''


# --------------------------------------------------------------------------
# ФАЗЫ
# --------------------------------------------------------------------------

def фаза_осмотр():
    """Живой ли дом, на месте ли якоря кругов до 64. Без якорей —
    честный стоп ДО любых изменений."""
    log("--- Фаза 0: осмотр дома")
    файлы = ("core/brain.py", "core/agent.py", "core/dialog.py",
             "tests/test_brain.py")
    for п in файлы:
        if not (DOM / п).exists():
            bad("нет файла: " + п)
    if RED:
        return False
    тексты = {}
    for п in файлы:
        тексты[п], _, _ = читать(DOM / п)
    якоря = (
        ("core/brain.py", B1_OLD, "brain: is_refusal"),
        ("core/brain.py", B2_OLD, "brain: попытки ask_json"),
        ("core/brain.py", B3_OLD, "brain: улика Ф81"),
        ("core/brain.py", B4_OLD, "brain: точка брака"),
        ("core/brain.py", B5_OLD, "brain: финальный raise"),
        ("core/brain.py", B6_OLD, "brain: превью троттль"),
        ("core/brain.py", B7_OLD, "brain: превью хвост"),
        ("core/brain.py", B8_OLD, "brain: превью без SSE"),
        ("core/brain.py", B9_OLD, "brain: сообщение Создателя"),
        ("core/agent.py", A1_OLD, "agent: голова handle"),
        ("core/agent.py", A2_OLD, "agent: _act"),
        ("core/agent.py", A3_OLD, "agent: read_file"),
        ("core/agent.py", A4_OLD, "agent: память ответов"),
        ("core/dialog.py", D1_OLD, "dialog: класс DialogStore"),
        ("core/dialog.py", D2_OLD, "dialog: сверхбюджетный ход"),
        ("tests/test_brain.py", T1_OLD, "тест: якорь превью круга 36"),
    )
    for п, якорь, имя in якоря:
        if MARK in тексты[п]:
            continue      # файл круга 64 уже стоит — его якоря съедены
        н = тексты[п].count(якорь)
        if н != 1:
            bad("якорь «%s» в %s найден %d раз (ждал 1): %s"
                % (имя, п, н, якорь[:60].replace("\n", " ")))
    if RED:
        return False
    ok("якоря кругов до 64 на месте — дом узнаю")
    return True


def фаза_музей():
    """Ф75-2: полка «до_операции» для каждого файла круга."""
    log("--- Фаза 1: музей патчей (Ф75-2)")
    номер = следующий_патч()
    полка = DOM / "data" / "patches" / ("%04d" % номер)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    файлы = ["core/brain.py", "core/agent.py", "core/dialog.py",
             "tests/test_brain.py"]
    полка.mkdir(parents=True, exist_ok=True)
    for отн in файлы:
        копия = полка / (музей_имя(отн) + ".до_операции_" + ts)
        копия.write_bytes((DOM / отн).read_bytes())
    manifest = {"круг": 64, "формат": "Ф75-2",
                "время": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "патч": "%04d" % номер,
                "файлы": [{"путь": отн} for отн in файлы],
                "музей": [{"путь": "tests/test_dodelai_otvet_k64.py",
                           "куда": "tests/test_dodelai_otvet_k64.py"}],
                "кто": "marfa_repair_18.py (круг 64)",
                "причина": "Создатель: «марфа недоделывает, она пишет "
                           "минуту и прекращает диалог в чате»",
                "откат": "python marfa_repair_18.py --rollback-64"}
    (полка / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    ok("полка %04d: %d файлов «до_операции» + manifest" % (номер, len(файлы)))
    return номер


def _план_мозг(текст):
    """core/brain.py: помощники + спасатель + превью + кламп."""
    if MARK in текст:
        ok("core/brain.py: круг 64 уже стоит — пропускаю")
        return текст
    for якорь, имя in ((B1_OLD, "B1"), (B2_OLD, "B2"), (B3_OLD, "B3"),
                       (B4_OLD, "B4"), (B5_OLD, "B5"), (B6_OLD, "B6"),
                       (B7_OLD, "B7"), (B8_OLD, "B8"), (B9_OLD, "B9")):
        if текст.count(якорь) != 1:
            bad("brain.py: якорь %s найден %d раз (ждал 1)"
                % (имя, текст.count(якорь)))
            return None
    текст = текст.replace(B1_OLD, B1_NEW, 1)
    текст = текст.replace(B2_OLD, B2_NEW, 1)
    текст = текст.replace(B3_OLD, B3_NEW, 1)
    текст = текст.replace(B4_OLD, B4_NEW, 1)
    текст = текст.replace(B5_OLD, B5_NEW, 1)
    текст = текст.replace(B6_OLD, B6_NEW, 1)
    текст = текст.replace(B7_OLD, B7_NEW, 1)
    текст = текст.replace(B8_OLD, B8_NEW, 1)
    текст = текст.replace(B9_OLD, B9_NEW, 1)
    if not текст.endswith("\n"):
        текст += "\n"
    return текст


def _план_агент(текст):
    """core/agent.py: документ целиком + save_document + кэш."""
    if MARK in текст:
        ok("core/agent.py: круг 64 уже стоит — пропускаю")
        return текст
    for якорь, имя in ((A1_OLD, "A1"), (A2_OLD, "A2"),
                       (A3_OLD, "A3"), (A4_OLD, "A4")):
        if текст.count(якорь) != 1:
            bad("agent.py: якорь %s найден %d раз (ждал 1)"
                % (имя, текст.count(якорь)))
            return None
    текст = текст.replace(A1_OLD, A1_NEW, 1)
    текст = текст.replace(A2_OLD, A2_NEW, 1)
    текст = текст.replace(A3_OLD, A3_NEW, 1)
    текст = текст.replace(A4_OLD, A4_NEW, 1)
    if not текст.endswith("\n"):
        текст += "\n"
    return текст


def _план_диалог(текст):
    """core/dialog.py: честная история — головой и хвостом."""
    if MARK in текст:
        ok("core/dialog.py: круг 64 уже стоит — пропускаю")
        return текст
    for якорь, имя in ((D1_OLD, "D1"), (D2_OLD, "D2")):
        if текст.count(якорь) != 1:
            bad("dialog.py: якорь %s найден %d раз (ждал 1)"
                % (имя, текст.count(якорь)))
            return None
    текст = текст.replace(D1_OLD, D1_NEW, 1)
    текст = текст.replace(D2_OLD, D2_NEW, 1)
    if not текст.endswith("\n"):
        текст += "\n"
    return текст


def _план_тест_мозга(текст):
    """tests/test_brain.py: якорь превью — на новый закон круга 64."""
    if MARK in текст:
        ok("tests/test_brain.py: круг 64 уже стоит — пропускаю")
        return текст
    if текст.count(T1_OLD) != 1:
        bad("test_brain.py: якорь превью найден %d раз (ждал 1)"
            % текст.count(T1_OLD))
        return None
    return текст.replace(T1_OLD, T1_NEW, 1)


def фаза_вживление():
    """Готовлю ВСЕ тексты в памяти, записываю разом: без полупатчей."""
    log("--- Фаза 2: вживление круга 64")
    планы = []
    for отн, план in (("core/brain.py", _план_мозг),
                      ("core/agent.py", _план_агент),
                      ("core/dialog.py", _план_диалог),
                      ("tests/test_brain.py", _план_тест_мозга)):
        текст, bom, crlf = читать(DOM / отн)
        новый = план(текст)
        if новый is None:
            return False
        if новый != текст:
            планы.append((отн, новый, bom, crlf))
    for отн, текст, bom, crlf in планы:
        писать(DOM / отн, текст, bom, crlf)
        ok("вживлён: " + отн)
    if not планы:
        ok("все вживления круга 64 уже стояли")
    return True


def фаза_тесты():
    log("--- Фаза 3: золотой якорь круга")
    п = DOM / "tests" / "test_dodelai_otvet_k64.py"
    писать(п, ТЕСТ_КРУГА)
    ok("якорь записан: tests/test_dodelai_otvet_k64.py")


def фаза_синтаксис():
    log("--- Фаза 4: синтаксис и импорт вживлённого")
    было = len(RED)
    for отн in ("core/brain.py", "core/agent.py", "core/dialog.py",
                "tests/test_brain.py", "tests/test_dodelai_otvet_k64.py"):
        try:
            ast.parse((DOM / отн).read_bytes())
            ok("синтаксис жив: " + отн)
        except SyntaxError as e:
            bad("синтаксис болен: %s — %s" % (отн, e))
    код, out = run([PY, "-c",
                    "import sys; sys.path.insert(0, '.'); "
                    "from core.brain import _salvage_cut_answer, "
                    "_preview_clean, BRAIN_CUT_NOTE; "
                    "from core.agent import Agent; "
                    "assert hasattr(Agent, '_turn_document_fit'); "
                    "from core.dialog import _cap_head_tail; "
                    "print('органы круга 64 живы')"])
    if код == 0 and "живы" in out:
        ok("импорт органов: спасатель, документ, история — живы")
    else:
        bad("импорт органов упал: " + tail(out))
    return len(RED) == было


def фаза_батарея():
    log("--- Фаза 5: батарея круга 64 (якоря кругов 55-64)")
    тесты = ["tests/test_dodelai_otvet_k64.py",
             "tests/test_brain.py",
             "tests/test_auto_fix_k63.py",
             "tests/test_sb_button_k62.py",
             "tests/test_tasks.py",
             "tests/test_selfbuild.py"]
    существ = [т for т in тесты if (DOM / т).exists()]
    if not существ:
        bad("тесты круга не найдены")
        return False
    код, out = run([PY, "-m", "pytest"] + существ + ["-q", "--no-header"],
                   timeout=900)
    if "No module named pytest" in out:
        log("pytest не установлен — прогон пропущен "
            "(якоря проверены синтаксисом и импортом)")
        return True
    последняя = tail(out, 2)
    if код == 0:
        ok("батарея зелёная: " + последняя)
        return True
    bad("батарея красная: " + последняя)
    return False


def фаза_откат():
    """--rollback-64: круг возвращается из музейной полки круга 64."""
    log("--- Откат круга 64 (музей Ф75-2)")
    корень = DOM / "data" / "patches"
    if not корень.exists():
        bad("музея патчей нет — откатывать нечем")
        return
    мои = []
    for п in sorted(корень.iterdir()):
        м = п / "manifest.json"
        if not м.exists():
            continue
        try:
            данные = json.loads(м.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if not isinstance(данные, dict):
            continue
        if данные.get("круг") == 64 \
                and "marfa_repair_18" in str(данные.get("кто", "")):
            мои.append((п, данные))
    if not мои:
        bad("полка круга 64 в музее не найдена — откатывать нечем")
        return
    полка, манифест = мои[-1]
    for файл in манифест.get("файлы", []):
        отн = файл.get("путь")
        if not отн:
            continue
        копии = sorted(полка.glob(музей_имя(отн) + ".до_операции_*"))
        if not копии:
            bad("музейная копия не найдена: " + отн)
            continue
        цель = DOM / отн
        цель.parent.mkdir(parents=True, exist_ok=True)
        цель.write_bytes(копии[-1].read_bytes())
        ok("вернул: " + отн)
    тест = DOM / "tests" / "test_dodelai_otvet_k64.py"
    if тест.exists():
        тест.unlink()
        ok("снял якорь: tests/test_dodelai_otvet_k64.py")
    ok("круг 64 откачен — дом вернулся в круг 63.")
    log("Перезапуск: Стоп_Марфа → Старт_Марфа")


def _круг_уже_стоит():
    """Идемпотентность: все следы круга 64 на месте? (маркер во всех
    трёх файлах + якорь-тест). Частичный след лечится фазами ниже:
    файлы с маркером пропускаются, без маркера — вживляются заново."""
    якорь = DOM / "tests" / "test_dodelai_otvet_k64.py"
    if not якорь.exists():
        return False
    for отн in ("core/brain.py", "core/agent.py", "core/dialog.py",
                "tests/test_brain.py"):
        п = DOM / отн
        try:
            if not п.exists() or MARK not in п.read_text(
                    encoding="utf-8-sig"):
                return False
        except Exception:
            return False
    return True


def main():
    log("МАРФА — ремонт круг 64 «ДОДЕЛАЙ ОТВЕТ»")
    log("дом: " + str(DOM))
    log("")
    if "--rollback-64" in sys.argv:
        фаза_откат()
        flush_log()
        sys.exit(1 if RED else 0)

    if _круг_уже_стоит():
        log("Круг 64 уже стоит (идемпотентность) — проверяю только батарею.")
        log("")
        if фаза_батарея():
            log("")
            log("--- Итог: круг 64 цел, батарея зелёная.")
            flush_log()
            sys.exit(0)
        flush_log()
        sys.exit(1)

    if not фаза_осмотр():
        log("")
        log("--- Итог: осмотр красный — дом не тронут. Якорей нет,")
        log("    вживлять некуда: пришли core/brain.py, core/agent.py и")
        log("    core/dialog.py с живого дома — разберусь по следам.")
        flush_log()
        sys.exit(1)

    фаза_музей()
    if not фаза_вживление():
        log("")
        log("--- Итог: вживление красное — дом не тронут (музейная полка")
        log("    уже снята, но файлы не менялись).")
        flush_log()
        sys.exit(1)
    фаза_тесты()
    синтаксис_ок = фаза_синтаксис()
    батарея_ок = фаза_батарея() if синтаксис_ок else False

    log("")
    log("--- Итог круга 64")
    if RED:
        for с in RED:
            log("КРАСНОЕ: " + с)
        log("Откат всего круга: python marfa_repair_18.py --rollback-64")
        flush_log()
        sys.exit(1)
    log("Готово: Марфа больше не бросает разговор на полслове. Что теперь:")
    log("  1. Перезапусти дом: Стоп_Марфа → Старт_Марфа (закон v1.12).")
    log("  2. Длинный ответ больше не умирает на «Ошибка: не дал валидный")
    log("     JSON»: если ответ длиннее минуты печати — Марфа отдаст")
    log("     написанное с меткой «скажи „продолжи“» и продолжит с места")
    log("     обрыва по твоему слову.")
    log("  3. Длинные документы (протоколы, статьи) дом сохраняет ЦЕЛИКОМ")
    log("     на полку data/inbox/ — «протокол обрезался контекстом»")
    log("     больше не случится. Попроси «положи в data/…» — Марфа")
    log("     позовёт save_document, файл доедет целиком, без пересказа.")
    log("  4. Откат всего круга: python marfa_repair_18.py --rollback-64")
    log("")
    log("Лог круга: " + str(LOG))
    flush_log()
    sys.exit(0)


if __name__ == "__main__":
    main()
