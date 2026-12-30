# -*- coding: utf-8 -*-
"""Круг 52 — уточнение К1 аудита-5: свой тест-дом разрешён, чужие — нет.

Батарея держит свежий тест-дом во временной зоне (marfa_dev_NNN) — это
маркированный марфинский участок. Чужие системные папки домом быть не могут.
"""
import os
import tempfile

from core import config


def test_own_test_home_in_temp_allowed():
    raw = os.path.join(tempfile.gettempdir(), "marfa_dev_100")
    assert config._marfa_test_home(raw) is True


def test_temp_root_itself_is_not_a_home():
    assert config._marfa_test_home(tempfile.gettempdir()) is False


def test_alien_folder_in_temp_rejected():
    raw = os.path.join(tempfile.gettempdir(), "someone_else")
    assert config._marfa_test_home(raw) is False


def test_system_folder_rejected():
    root = os.environ.get("SystemRoot") or os.environ.get("WINDIR") or "C:\\Windows"
    assert config._marfa_test_home(os.path.join(root, "System32")) is False


def test_marfa_dev_outside_temp_rejected():
    root = os.environ.get("SystemRoot") or "C:\\Windows"
    assert config._marfa_test_home(os.path.join(root, "marfa_dev_1")) is False
