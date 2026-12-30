# -*- coding: utf-8 -*-
"""КРУГ 51 «ЛЁГКИЙ ДОМ» — якоря.

Болезнь (разбор окна кнопки 99, 17.12 01:15): тонкая связка дома
main --not a3f8fbd --not e9bc778 вышла 741 451 205 байт, а полная
кнопки 98 — 757 МБ. Арифметика докатала причину: полная ~ тонкая
(757 ~ 741 + 16) — старая линия ДО a3f8fbd ТОНКАЯ, весь жир живёт в
НОВОМ слое дома: f87d040/13b8508 (точки сохранения кнопки 98,
git add -A БЕЗ страховки 50 МБ, какая есть у кнопки 80) и слиянии
96612ab. Втащил: сборку хирургии 14.12 llama_cuda/ — ПОДЧЁРКИВАНИЕ
(игнор круга 48 закрывал только ДЕФИС llama-cuda/) и голосовые
модели у корня. Батарея дома при этом НЕ БЕЖАЛА ВОВСЕ: в venv нет
pytest («No module named pytest» — немая батарея кнопки 98). Приём
круга 50 состоялся: 96612ab «приём: архитектор ... (усыновление)»,
e9bc778 в истории дома — хвост круга 51 сошьётся.

Замок круга — КНОПКА 100 «ЛЁГКИЙ ДОМ» (хирургия истории дома):
- ЖИР — НЕ ИСТОРИЯ: .gitignore закрывает llama_cuda/ (подчёркивание!)
  и модели у корня (/*.pt /*.onnx /*.ckpt *.wav);
- СПАСАТЕЛЬНЫЙ КРУГ: старая линия НЕ удаляется — ветка salvage/krug51;
- main ВСТАЁТ НА ХВОСТ: reset на голову принятого хвоста + чекаут
  канона, дом. рантайм (data/) не трогается — он в игноре;
- ПОЧИНКА БАТАРЕИ: нет pytest — pip install pytest, один раз;
- ЩИТ ЛЁГКОСТИ: пуш меряется guard-связкой (main --not origin/main),
  тяжелее 20 МБ — честный отказ, не ff — честный отказ;
- УБОРКА ТРАНСПОРТОВ: старые связки outgoing/ — не история (М9 в git
  и в спасательной ветке);
- ОТВЕТ БЕЗ БАНДЛА: нового кода у дома нет — окно + протокол батарей,
  станция видит пуш на GitHub сама.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

BAT99 = ROOT / "scripts" / "99_тонкий_ответ.bat"
BAT100 = ROOT / "scripts" / "100_лёгкий_дом.bat"
GITIGNORE = ROOT / ".gitignore"
PROTOCOL = ROOT / "docs" / "SYNC_PROTOCOL_v1.md"
KRUG50 = "e9bc778cde77bc7c82c75e03a2756526572f360a"


def _t(p: Path) -> str:
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


# ------------------- закон 1: жир — не история (игнор) -------------------

def test_gitignore_closes_llama_cuda_underscore():
    """Дыра игнора круга 48: закрывали ДЕФИС (llama-cuda/), сборка
    хирургии 14.12 живёт в llama_cuda/ — ПОДЧЁРКИВАНИЕ, ~700 МБ
    прошли мимо и втащились в точки сохранения. Продление: старый
    дефис-игнор круга 48 тоже живёт."""
    g = _t(GITIGNORE)
    assert "llama_cuda/\n" in g                     # новый, подчёркивание
    assert "llama-cuda/\n" in g                     # старый, дефис — продление
    assert g.index("llama_cuda/\n") > g.index("llama-cuda/\n")


def test_gitignore_closes_root_models_and_wavs():
    """Голосовые модели у корня и записи — рантайм, не история:
    /*.pt /*.onnx /*.ckpt — только у корня, чужие тестовые
    фикстуры в глубине дерева не задеваю; *.wav — нигде."""
    g = _t(GITIGNORE)
    for pat in ("/*.pt", "/*.onnx", "/*.ckpt", "*.wav"):
        assert pat in g


# ------------------- закон 2: кнопка 100, конвейер за одно нажатие -------------------

def test_button100_exists():
    assert BAT100.is_file(), "кнопка scripts/100_лёгкий_дом.bat пропала"


def test_button100_pipeline_one_press():
    """Один прогон до конца: сохранение + спасательный круг -> приём
    хвоста -> тишина -> батарея ДО -> хирургия -> батарея ПОСЛЕ ->
    пуш -> уборка -> подъём. Порядок сверяю по командам, не по
    легенде (урок круга 50: команды точнее слов)."""
    t = _t(BAT100)
    assert "точка сохранения перед хирургией круга 51" in t
    assert "call :accept_tail" in t
    assert "call Стоп_Марфа.bat" in t
    assert "git reset -q %TIP%" in t
    assert "git checkout %TIP% -- ." in t
    assert "git push origin main" in t
    assert "start_marfa.py" in t
    assert t.index("точка сохранения перед хирургией круга 51") \
        < t.index("call :accept_tail")
    assert t.index("call :accept_tail") < t.index("git reset -q %TIP%")
    assert t.index("call :battery_do") < t.index("git reset -q %TIP%")
    assert t.index("git reset -q %TIP%") < t.index("call :battery_posle")
    assert t.index("git checkout %TIP% -- .") < t.index("git push origin main")
    assert t.index("git push origin main") < t.index("start_marfa.py")


def test_button100_salvage_branch_keeps_old_line():
    """ЗАКОН «СПАСАТЕЛЬНЫЙ КРУГ»: жирная линия не удаляется — уезжает
    в ветку salvage/krug51; повторный прогон ветку НЕ двигает (иначе
    второй прогон уронил бы спасательный круг на худой main)."""
    t = _t(BAT100)
    assert "git branch salvage/krug51" in t
    assert "salvage/krug51 уже лежит с прошлого прогона — не трогаю" in t
    assert t.index("git rev-parse --verify salvage/krug51") \
        < t.index("git branch salvage/krug51")


def test_button100_tail_must_be_sewn_on_krug50():
    """Хвостом признаю только связку, сшитую на круг 50 (e9bc778) —
    чужая или битая история не встанет на main. Без хвоста и без
    круга 50 в истории — честный отказ, а не усыновление чего попало."""
    t = _t(BAT100)
    sub = t[t.index("\n:accept_tail"):]
    assert "git merge-base --is-ancestor %s FETCH_HEAD" % KRUG50 in sub
    assert "не сшит на круг 50" in sub
    assert "Сначала прогони кнопки 98 и 99" in t


def test_button100_verifies_bundle_before_fetch():
    """ЗАКОН «ПРОВЕРКА ДО ВСКРЫТИЯ» (продление v3.10): подметание
    tmp_pack-обрезков мёртвого fetch, потом verify ЦЕЛИКОМ, потом
    fetch — команды, не комментарии."""
    t = _t(BAT100)
    sub = t[t.index("\n:accept_tail"):]
    assert 'for %%p in (".git\\objects\\pack\\tmp_pack_*")' in sub
    assert 'del /q "%%~p"' in sub
    assert "git bundle verify %1" in sub
    assert "git fetch %1 main" in sub
    assert sub.index('for %%p in (".git\\objects\\pack\\tmp_pack_*")') \
        < sub.index("git bundle verify %1")
    assert sub.index("git bundle verify %1") < sub.index("git fetch %1 main")


def test_button100_one_bad_bundle_does_not_kill_loop():
    """ЗАКОН «СБОЙ ОДНОГО — НЕ СМЕРТЬ ПЕТЛИ» (продление круга 50):
    неприятие одной связки едет к следующей, свежайшая побеждает."""
    t = _t(BAT100)
    assert "Еду к следующей, петля не роняется" in t
    assert "if not defined TIP call :accept_tail" in t


def test_button100_battery_repair():
    """ЗАКОН «ПОЧИНКА БАТАРЕИ»: немая батарея кнопки 98 была без
    pytest — кнопка ставит его сама, один раз, честно говорит о
    неудаче без сети и НЕ роняет хирургию."""
    t = _t(BAT100)
    assert "No module named pytest" in t
    assert '"%PY%" -m pip install pytest' in t
    assert "немая батарея кнопки 98" in t
    assert "pytest не ставится — сети нет?" in t
    assert t.index('"%PY%" -m pytest --version') \
        < t.index('"%PY%" -m pip install pytest')


def test_button100_two_batteries_with_protocol():
    """Батарея ДО — по слитой линии (сборка дома для разборов),
    батарея ПОСЛЕ — по канону хвоста (доказательство). Обе — в
    свежем тест-доме марфа_dev_100, протоколы в logs, копия обоих —
    исходящая marfa-battery.txt; печать хвостов — PowerShell
    (кракозябры type в окне кнопки 99 — живой урок)."""
    t = _t(BAT100)
    assert "MARFA_HOME=%TEMP%\\marfa_dev_100" in t
    assert "logs\\tests_do.txt" in t
    assert "logs\\tests_posle.txt" in t
    assert "copy /y /b logs\\tests_do.txt+logs\\tests_posle.txt outgoing\\marfa-battery.txt" in t
    assert 'Get-Content -Path \'logs\\tests_posle.txt\' -Tail 8' in t
    assert t.index("call :battery_do") < t.index("call :battery_posle")


def test_button100_light_push_guard():
    """ЗАКОН «ЩИТ ЛЁГКОСТИ»: пуш меряется guard-связкой
    (main --not origin/main — ровно то, что уедет в GitHub);
    тяжелее 20 МБ — честный отказ; не ff — честный отказ;
    нечего пушить — честное «уже на месте»."""
    t = _t(BAT100)
    assert 'git bundle create "%TEMP%\\marfa_guard.bundle" main --not %ORIGH%' in t
    assert "GUARDMB" in t
    assert "порог щита лёгкости 20 МБ" in t
    assert "пуш не ff, не делаю" in t
    assert "GitHub уже на голове хвоста" in t
    assert t.index('marfa_guard.bundle') < t.index("git push origin main")


def test_button100_cleanup_of_transports():
    """ЗАКОН «УБОРКА ТРАНСПОРТОВ»: принятые связки incoming и старые
    тяжёлые связки outgoing (~30 ГБ у дома) — не история: М9 живёт в
    git-истории и в спасательной ветке. Счёт честный, в мегабайтах."""
    t = _t(BAT100)
    assert "for %%f in (incoming\\*.bundle)" in t
    assert "for %%f in (outgoing\\*.bundle)" in t
    assert "FREEDMB+=%%~zf/1048576" in t
    assert "связки не история" in t


def test_button100_honest_answer_without_bundle():
    """ОТВЕТ БЕЗ БАНДЛА: после хирургии у дома нет нового кода —
    ответ = окно целиком + протокол батарей; пустую связку git
    собирать честно отказывается, а пуш станция видит сама."""
    t = _t(BAT100)
    assert "Бандл НЕ нужен" in t
    assert "outgoing\\marfa-battery.txt" in t


def test_button100_shares_one_loop_guard():
    """Страж одной петли — ОБЩИЙ замок с кнопками 80/98/99
    (marfa_sync.pid, закон круга 21)."""
    t = _t(BAT100)
    assert "marfa_sync.pid" in t
    assert "Прогон уже идёт" in t


def test_button100_temp_copy_launcher_krug19():
    """Работаю с временной копии (закон круга 19): слияние может
    переписать тело кнопки прямо посреди приёма хвоста."""
    t = _t(BAT100)
    assert "%TEMP%\\marfa_100_run.bat" in t
    assert t.count('cmd /c ""%TEMP%\\marfa_100_run.bat" %*"') == 1


def test_button100_no_tokens_in_chat():
    """СТРАЖ Ф105: токены не печатаются — ссылка на лекарство без
    секрета (продление закона на новую кнопку)."""
    t = _t(BAT100)
    assert "Ф105" in t
    assert "GITHUB_PUSH.md" in t


def test_button100_fail_voice_and_raise_home():
    """Голос упавшего шага (круг 28) + авария не оставляет дом
    лежащим: если кнопка его гасила — :fail поднимает обратно."""
    t = _t(BAT100)
    assert "Упал шаг: %STEP%" in t
    tail = t[t.index("\n:fail"):]
    assert "start_marfa.py" in tail
    assert "Дом поднимаю обратно" in tail


def test_button100_crlf_and_utf8_bytes():
    """cmd.exe читает батник по байтовым смещениям — кнопки живут в
    CRLF/UTF-8 (закон .gitattributes круга 19.11)."""
    raw = BAT100.read_bytes()
    assert b"\r\n" in raw
    raw.decode("utf-8")            # не бросается — значит UTF-8


# ------------------- закон 3: кнопка 99 пережила откат среза -------------------

def test_button99_survives_the_rollback():
    """Кнопка 99 «тонкий ответ» восстановлена после отката среза
    станции (ремонт 1183677, оригинал e8c3797): механика та же —
    тонкая связка --not, крыска cmd.exe не используется."""
    assert BAT99.is_file(), "кнопка scripts/99_тонкий_ответ.bat пропала"
    t = _t(BAT99)
    assert "тонкий ответ" in t
    assert "--not a3f8fbdffa2ef17fb413a405723f63e840d2c5fd" in t
    raw = BAT99.read_bytes()
    assert b"\r\n" in raw


# ------------------- закон 4: протокол v1.15 -------------------

def test_protocol_names_v1_15_laws():
    """Протокол v1.15 называет законы круга 51 — книга не молчит
    (урок круга 17). Цитата может переноситься строками — разворачиваю."""
    doc = _t(PROTOCOL)
    flat = doc.replace("\n> ", " ")
    assert "ПРОТОКОЛ СИНХРОНИЗАЦИИ v1.15" in doc
    assert "ЛЁГКИЙ ДОМ" in flat
    assert "СПАСАТЕЛЬНЫЙ КРУГ" in flat
    assert "ЖИР — НЕ ИСТОРИЯ" in flat
    assert "6б" in flat                     # раздел кнопки 100
    # продление: круги 48/50 в истории протокола не вытерты
    assert "v1.14" in doc
    assert "llama_cuda/" in flat
