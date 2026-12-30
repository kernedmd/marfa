# -*- coding: utf-8 -*-
"""КРУГ 48 «ГОЛОС ПАНЕЛИ И УШИ ЧЕРЕЗ БРАУЗЕР» — якоря.

Болезнь: Создатель за RDP. Микрофон его машины до дома не доходит
(тишина вместо ошибки — главная боль), колонки дома — до его ушей.
Круг замыкает обе цепи панелью: уши живут в браузере Создателя
(getUserMedia → WAV 16 кГц моно → /api/ears/record → Тот ЖЕ голосовой
закон дома), рот — тоже в браузере (/api/tts → горло → <audio>).

Законы круга, проверяемые здесь:
- ОДИН ДОМ, ОДНИ ЗАКОНЫ: браузерные уши едут тем же маршрутом, что
  микрофон (handle_phrase, слово «Марфа» обязательно), источник —
  только отметка origin в журнале («panel»/«mic»);
- СЫРОЙ ГОЛОС (№485): сервер НЕ пересобирает звук — формат проверяет
  и отказывает честно, а не лечит тихо;
- ОДИН ГОЛОС НА ДОМ (Ф122): /api/tts говорит голосом throat_speaker —
  тем же, что рот дома (winsound), не своей догадкой;
- УБОРКА ПО УКАЗУ КРУГА 47: 25 МБ zip-сборки llama и следы ручной
  правки chat.html — ИЗ ДЕРЕВА (М9: история хранит всё), .gitignore
  не пустит их обратно.
"""
import json
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import config  # noqa: E402
from web.app import app  # noqa: E402
from sensors import ear_bridge  # noqa: E402


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "HOME_DIR", tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path / "logs")
    monkeypatch.setattr(config, "VOICE_DIR", tmp_path / "data" / "voice")
    monkeypatch.setattr(config, "VOICE_LOG_FILE",
                        tmp_path / "data" / "voice" / "voice_log.jsonl")
    monkeypatch.setattr(config, "VOICE_STATUS_FILE",
                        tmp_path / "data" / "voice" / "status.json")
    config.ensure_dirs()
    (tmp_path / "data" / "voice").mkdir(parents=True, exist_ok=True)
    yield tmp_path


@pytest.fixture()
def client(home, monkeypatch):
    app.config["TESTING"] = True
    return app.test_client()


def _wav(rate: int = 16000, channels: int = 1, bits: int = 16,
         secs: float = 1.0, fmt_: int = 1, extra_chunk: bool = False) -> bytes:
    """Собрать честный WAV в памяти (как это делает браузер панели)."""
    frames = int(rate * secs)
    data = b"\x01\x00" * frames          # тихий, но не нулевой PCM
    if bits != 16:
        data = b"\x01" * frames
    fmt = struct.pack("<HHIIHH", fmt_, channels, rate,
                      rate * channels * bits // 8, channels * bits // 8, bits)
    out = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVE"
    if extra_chunk:
        junk = "круг48 ".encode("utf-8")[:-1]   # 11 байт — нечётный чанк
        out += b"LIST" + struct.pack("<I", len(junk) - 1) + junk  # нечётный чанк
    out += b"fmt " + struct.pack("<I", len(fmt)) + fmt
    out += b"data" + struct.pack("<I", len(data)) + data
    return out


# ---------- /api/tts: горло панели ----------

def test_tts_passes_voice_through(client, monkeypatch):
    """Текст → байты горла ДОСЛОВНО; голос — throat_speaker дома."""
    calls = {}

    def fake_synth(text, speaker=None, rate=0, volume=100, timeout=None):
        calls["text"] = text
        calls["speaker"] = speaker
        return True, b"RIFF----WAVEfake"

    import core.voice as voice_mod
    import core.throat as throat_mod
    monkeypatch.setattr(throat_mod, "synthesize", fake_synth)
    monkeypatch.setattr(voice_mod, "throat_speaker",
                        lambda: "baya", raising=True)
    r = client.post("/api/tts", json={"text": "Привет, Создатель"})
    assert r.status_code == 200
    assert r.mimetype == "audio/wav"
    assert r.data == b"RIFF----WAVEfake"
    assert calls["text"] == "Привет, Создатель"
    assert calls["speaker"] == "baya"      # один голос на дом (Ф122)


def test_tts_refuses_empty_and_too_long(client):
    """Пустой текст и роман — честные 400: длинное глазами (закон
    авто-озвучки REPLY_LIMIT), панель не читает вслух трактаты."""
    from core.voice import REPLY_LIMIT
    r1 = client.post("/api/tts", json={"text": "   "})
    assert r1.status_code == 400
    assert "пустой" in r1.get_json()["error"]
    r2 = client.post("/api/tts", json={"text": "а" * (REPLY_LIMIT + 1)})
    assert r2.status_code == 400
    assert "глазами" in r2.get_json()["error"]


def test_tts_honest_when_throat_silent(client, monkeypatch):
    """Горло спит — панель говорит правду (503 + причина), не молчит."""
    import core.throat as throat_mod
    monkeypatch.setattr(throat_mod, "synthesize",
                        lambda *a, **k: (False, "горло не ответило: тишина"))
    r = client.post("/api/tts", json={"text": "проверка"})
    assert r.status_code == 503
    assert "горло не ответило" in r.get_json()["error"]


# ---------- /api/ears/record: уши через браузер ----------

def test_ears_record_full_route(client, monkeypatch):
    """Валидная запись → 202, фраза едет в handle_phrase ТЕМ ЖЕ
    законом: 16 кГц, had_voice=True, origin=«panel» (не «mic»)."""
    got = {}
    done = threading.Event()

    def fake_handle(pcm, sample_rate=16000, had_voice=True, origin="mic"):
        got["pcm"] = pcm
        got["rate"] = sample_rate
        got["had_voice"] = had_voice
        got["origin"] = origin
        done.set()
        return {"event": "exchange", "phrase": "Марфа", "answer": "…"}

    monkeypatch.setattr(ear_bridge, "handle_phrase", fake_handle)
    monkeypatch.setattr(ear_bridge, "voice_busy", lambda: False)
    wav = _wav(secs=1.0)
    r = client.post("/api/ears/record", data=wav,
                    content_type="audio/wav")
    assert r.status_code == 202
    assert r.get_json()["ok"] is True
    assert done.wait(5), "нитка ушей не проснулась за 5 с"
    assert got["origin"] == "panel"
    assert got["had_voice"] is True
    assert got["rate"] == 16000
    assert got["pcm"] == b"\x01\x00" * 16000   # PCM вынут байт-в-байт


def test_ears_record_checks_format(client, monkeypatch):
    """Чужой формат — честный отказ: сервер НЕ пересобирает звук
    (№485, сырой голос), панель обязана кодировать 16 кГц моно PCM."""
    monkeypatch.setattr(ear_bridge, "voice_busy", lambda: False)
    r1 = client.post("/api/ears/record", data=b"not a wav at all",
                     content_type="audio/wav")
    assert r1.status_code == 400
    assert "WAV" in r1.get_json()["error"]
    r2 = client.post("/api/ears/record", data=_wav(rate=44100),
                     content_type="audio/wav")
    assert r2.status_code == 400
    assert "16 кГц" in r2.get_json()["error"]
    r3 = client.post("/api/ears/record", data=_wav(channels=2),
                     content_type="audio/wav")
    assert r3.status_code == 400
    assert "моно" in r3.get_json()["error"]


def test_ears_record_length_laws(client, monkeypatch):
    """Щелчок и лекция — честные отказы; потолки живут в config."""
    monkeypatch.setattr(ear_bridge, "voice_busy", lambda: False)
    r1 = client.post("/api/ears/record", data=_wav(secs=0.1),
                     content_type="audio/wav")
    assert r1.status_code == 400
    assert "коротко" in r1.get_json()["error"]
    monkeypatch.setattr(config, "PANEL_VOICE_MAX_SEC", 0.5)
    r2 = client.post("/api/ears/record", data=_wav(secs=1.0),
                     content_type="audio/wav")
    assert r2.status_code == 400
    assert "потолка" in r2.get_json()["error"]


def test_ears_record_busy_conflict(client, monkeypatch):
    """Уши уже слушают фразу — вторая запись не врывается (409)."""
    monkeypatch.setattr(ear_bridge, "voice_busy", lambda: True)
    r = client.post("/api/ears/record", data=_wav(secs=1.0),
                    content_type="audio/wav")
    assert r.status_code == 409
    assert "подожди" in r.get_json()["error"]


def test_wav_parser_walks_odd_chunks(client):
    """Парсер идёт по чанкам честно: нечётный LIST перед fmt/data
    не сбивает разбор (выравнивание чанков — закон RIFF)."""
    from web.app import _wav_to_pcm16_mono
    pcm, why = _wav_to_pcm16_mono(_wav(extra_chunk=True))
    assert pcm == b"\x01\x00" * 16000
    assert why == ""


# ---------- ear_bridge: origin в журнале (М9: журнал помнит чьи уши) ----------

def test_origin_lands_in_journal(home, monkeypatch):
    """Полный голосовой ход с origin=«panel» — отметка едет в журнал
    обмена; по умолчанию (микрофон дома) — «mic». Один закон, два уха."""
    monkeypatch.setattr(ear_bridge, "transcribe",
                        lambda pcm, rate=16000: ("Марфа, который час?", "осмотр"))
    reply = SimpleNamespace(text="Час дня.", source="brain",
                            meta={"tok": 84, "ptok": 3512})
    monkeypatch.setattr(ear_bridge, "_agent_answer", lambda *a, **k: reply)
    rec = ear_bridge.handle_phrase(b"\x01\x00" * 16000, 16000,
                                   had_voice=True, origin="panel")
    assert rec["event"] == "exchange"
    assert rec["origin"] == "panel"
    line = json.loads(Path(config.VOICE_LOG_FILE)
                      .read_text(encoding="utf-8").splitlines()[-1])
    assert line["origin"] == "panel"
    assert line["event"] == "exchange"

    monkeypatch.setattr(ear_bridge, "transcribe",
                        lambda pcm, rate=16000: ("Марфа, снова я", "осмотр"))
    rec2 = ear_bridge.handle_phrase(b"\x01\x00" * 16000, 16000)
    assert rec2["origin"] == "mic"          # по умолчанию — микрофон дома


# ---------- законы панели в config ----------

def test_panel_voice_laws_in_config():
    """Потолки записи — ЗАКОН в config (не догадка маршрута): 20 с,
    2 МБ приёма, 0,3 с минимум. Браузер кодирует те же числа."""
    assert config.PANEL_VOICE_MAX_SEC == 20
    assert config.PANEL_VOICE_MAX_BYTES == 2 * 1024 * 1024
    assert config.PANEL_VOICE_MIN_SEC == 0.3


# ---------- chat.html: якоря голоса и ушей в браузере ----------

def test_chat_html_voice_anchors():
    html = (ROOT / "web" / "templates" / "chat.html").read_text(
        encoding="utf-8")
    # рот в браузере: горло через /api/tts, автоголос, кнопка у ответа
    assert "/api/tts" in html
    assert "new Audio(" in html
    assert "marfa-autotts" in html
    assert "speakText" in html
    assert "saybtn" in html
    # уши в браузере: микрофон против RDP, тот же закон дома
    assert "/api/ears/record" in html
    assert "getUserMedia" in html
    assert "MediaRecorder" in html
    assert "new OfflineAudioContext(1, frames, 16000)" in html
    assert "MIC_CAP_SEC = 20" in html           # потолок как у ушей дома
    assert "услышала из браузера" in html        # метка происхождения фразы
    assert "marfa-mic" in html                   # выбор микрофона живёт
    # закон сырого голоса: 16 кГц моно — кодирует браузер, не сервер
    assert "16000, true" in html


# ---------- уборка по указу круга 47: канон чист, М9 хранит историю ----------

def test_canon_tree_clean_after_krug47_ukaz():
    """25 МБ zip и следы ручной правки — ИЗ ДЕРЕВА (git их не знает),
    .gitignore не пустит их обратно. М9 — историей: удалили из
    рабочего дерева, не из прошлого."""
    out = subprocess.run(
        ["git", "ls-files"], cwd=str(ROOT),
        capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    tracked = out.stdout
    assert "llama-b13034-bin-win-cpu-x64.zip" not in tracked
    assert "chat.html.BROKEN" not in tracked
    assert "копия" not in tracked
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "llama-b13034-bin-win-cpu-x64.zip" in gi
    assert "chat.html.BROKEN*" in gi
