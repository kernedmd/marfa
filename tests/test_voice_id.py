# -*- coding: utf-8 -*-
"""voice_id: офлайн-проверка на локальном снапшоте ECAPA (без сети)."""
import importlib.util
from pathlib import Path

import pytest

_HOME = Path(__file__).resolve().parent.parent
_MODEL = _HOME / "models" / "ecapa"
_HAS_SB = importlib.util.find_spec("speechbrain") is not None
_HAS_TORCH = importlib.util.find_spec("torch") is not None

pytestmark = pytest.mark.skipif(
    not (_HAS_SB and _HAS_TORCH and _MODEL.is_dir()),
    reason="нет speechbrain/torch или локального снапшота ECAPA")


@pytest.fixture(scope="module")
def vi(tmp_path_factory):
    from core.voice_id import VoiceIdentifier
    ref = tmp_path_factory.mktemp("voice") / "ref.npy"
    return VoiceIdentifier(ref_path=ref)


def test_enroll_verify_is_creator(vi):
    wav = _MODEL / "example1.wav"
    emb = vi.enroll(wav)
    assert emb.ndim == 1 and emb.size > 0
    assert vi.ref_path.exists()
    same = vi.verify(wav)
    assert same > 0.9, "тот же файл должен давать ~1: %s" % same
    assert vi.is_creator(wav)


def test_verify_without_ref_raises(tmp_path):
    from core.voice_id import VoiceIdentifier
    v = VoiceIdentifier(ref_path=tmp_path / "absent.npy")
    with pytest.raises(FileNotFoundError):
        v.verify(_MODEL / "example1.wav")
