# -*- coding: utf-8 -*-
r"""tests/test_router.py — Путь 3, Этап 2: маршрутизатор инструментов.

Приёмка ТЗ (дословно) + законы безопасности канона (запуск/удаление —
не ремонт; служба раньше файла; без файла — мозг).
"""
import pytest

from core import intent, router


# ---------- КРИТЕРИИ ПРИЁМКИ ТЗ ----------
def test_acceptance_rewrite_calls_repair():
    # «перепиши screenshot.py» -> repair, а не старый screenshot
    assert router.route(intent.INTENT_ACTION,
                        "перепиши screenshot.py") == (
        "repair", {"file": "screenshot.py", "requirement": ""})


def test_acceptance_restart_ears():
    # «подними уши» -> restart ears (restart_service(service="ears")
    # — так в ТЗ эти слова означают одно действие)
    assert router.route(intent.INTENT_ACTION, "подними уши") == (
        "restart_service", {"service": "ears"})


def test_acceptance_hello_goes_to_brain():
    assert router.route(intent.INTENT_CONVERSATION, "привет") is None
    assert router.route(intent.INTENT_CONVERSATION,
                        "привет, Марфа") is None


# ---------- службы (ТЗ: brain/eyes/panel/ears) ----------
@pytest.mark.parametrize("phrase,sid", [
    ("подними уши", "ears"),
    ("запусти уши", "ears"),
    ("подними мозг", "brain"),
    ("подними глаза", "eyes"),
    ("подними панель", "panel"),
    ("разбуди панель", "panel"),
])
def test_services(phrase, sid):
    assert router.route(intent.INTENT_ACTION, phrase) == (
        "restart_service", {"service": sid})


def test_service_beats_file():
    # служба раньше файла (закон порядка правил ТЗ)
    got = router.route(intent.INTENT_ACTION,
                       "подними уши и проверь mic.py")
    assert got == ("restart_service", {"service": "ears"})


# ---------- ремонт ----------
def test_repair_with_requirement():
    got = router.route(intent.INTENT_ACTION,
                      "почини core/agent.py: убери дубль строки")
    assert got == ("repair", {"file": "core/agent.py",
                              "requirement": "убери дубль строки"})


def test_repair_requirement_cap():
    got = router.route(intent.INTENT_ACTION,
                      "перепиши x.py: " + "слово " * 200)
    assert got[0] == "repair"
    assert len(got[1]["requirement"]) <= router.REQUIREMENT_CAP


def test_repair_drive_letter_is_not_requirement():
    # «C:» до файла — не требование: точка отсчёта — конец имени файла.
    # Диск отрезан матчем («marfa/core/x.py»), двоеточие диска
    # требованием не стало — требование распознано ПОСЛЕ файла.
    got = router.route(intent.INTENT_ACTION,
                      "перепиши C:/Marfa/core/x.py: сделай Y")
    assert got == ("repair", {"file": "marfa/core/x.py",
                              "requirement": "сделай Y"})


def test_subfolder_file():
    got = router.route(intent.INTENT_INFO, "покажи web/templates/chat.html")
    assert got == ("read_file", {"path": "web/templates/chat.html"})


# ---------- ЗАКОНЫ БЕЗОПАСНОСТИ КАНОНА ----------
def test_launch_file_is_not_repair():
    # «запусти X.py» — не ремонт: запуск не чинит (мозг решает сам)
    assert router.route(intent.INTENT_ACTION, "запусти test.py") is None


def test_delete_is_not_repair():
    # «удали X.py» — не ремонт: удаление по М9 — руки Создателя, не мозг
    assert router.route(intent.INTENT_ACTION, "удали test.py") is None


def test_info_without_file_goes_to_brain():
    assert router.route(intent.INTENT_INFO, "покажи журнал") is None
    assert router.route(intent.INTENT_INFO, "расскажи о себе") is None


def test_analysis_without_file_goes_to_brain():
    assert router.route(intent.INTENT_ANALYSIS, "почему ты грустишь") is None


# ---------- информация и анализ с файлом ----------
def test_info_with_file():
    assert router.route(intent.INTENT_INFO, "покажи screenshot.py") == (
        "read_file", {"path": "screenshot.py"})


def test_analysis_with_file():
    assert router.route(intent.INTENT_ANALYSIS,
                       "почему screenshot.py не работает") == (
        "analyze_file", {"path": "screenshot.py"})


# ---------- распознавание файлов ----------
def test_numbers_are_not_files():
    # «радиус 3.14» — не файл: расширения whitelist, а не «любые цифры»
    assert router.route(intent.INTENT_ACTION, "перепиши 3.14") is None


def test_backup_extension_is_not_a_command():
    assert router.route(intent.INTENT_ACTION, "перепиши 2.5 кг") is None


# ---------- броня ----------
def test_empty_text_is_none():
    assert router.route(intent.INTENT_ACTION, "") is None
    assert router.route(intent.INTENT_ACTION, None) is None


def test_unknown_intent_is_none():
    assert router.route("чужой-intent", "перепиши x.py") is None
