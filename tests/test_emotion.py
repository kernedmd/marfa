# -*- coding: utf-8 -*-
"""Сенсор эмоций текста: офлайн на локальном rubert-tiny2-cedr."""
import importlib.util
from pathlib import Path

import pytest

_HOME = Path(__file__).resolve().parent.parent
_MODEL = _HOME / "models" / "rubert-cedr"
_HAS = importlib.util.find_spec("transformers") is not None

pytestmark = pytest.mark.skipif(
    not (_HAS and _MODEL.is_dir()),
    reason="нет transformers или локального снапшота rubert-cedr")

LABELS = {"no_emotion", "joy", "sadness", "surprise", "fear", "anger"}


def test_empty_is_no_emotion():
    from core.emotion import sense
    assert sense("") == "no_emotion"
    assert sense("   ") == "no_emotion"


def test_sense_returns_known_label():
    from core.emotion import sense
    assert sense("я очень рад и счастлив сегодня") in LABELS
    assert sense("мне грустно и печально") in LABELS


def test_joy_detected():
    from core.emotion import sense
    assert sense("я счастлив и радостен, всё отлично") == "joy"
