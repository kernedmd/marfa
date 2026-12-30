# -*- coding: utf-8 -*-
"""tests/test_alive_k66.py — ЯКОРЬ КРУГА 66 «ДОДЕЛКА» (24.12.2026).

Живой лог Создателя №24-27: Марфа спросила разрешение вместо действия
(«Скажи — запущу и посмотрю, что выйдет?»), упёрлась в запрет
subprocess — и задача «починить уши» умерла на ошибке; кнопка 🔄
не работала. Круг 66 ставит закон доделки, два детектора в цикле хода,
орган fix_ears (уши — руками дома, без bat и без subprocess) и живую
кнопку жёсткого сброса кэша. Тесты держат каждое лекарство на цепи.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_закон_доделки_в_хвосте():
    from core.agent import Agent
    a = Agent()
    tail = a._turn_context("проверка", system_text="")
    assert "ЗАКОН ДОДЕЛКИ" in tail, "закона доделки нет в хвосте хода"


def test_детектор_вопроса_разрешения():
    from core.agent import _asks_permission
    # живой лог №25 — та самая фраза
    assert _asks_permission(
        "Думаю — да, если корень беды именно матрёшка. Но я устала, "
        "уши висят 975 секунд, и я не видела логи. Скажи — запущу "
        "и посмотрю, что выйдет?")
    assert _asks_permission("Думаешь, мне запустить его?")
    assert _asks_permission("Может, делать это сейчас?")
    # честные ответы и живые вопросы — мимо
    assert not _asks_permission(
        "Готово: модель ушей поднята, служба слушает.")
    assert not _asks_permission("Как тебя зовут?")
    assert not _asks_permission("Блокер: нет микрофона — воткни его "
                                "и ухо проснётся само.")


def test_детектор_провала_действия():
    from core.agent import _action_failed
    # живой лог №27 — тот самый отказ
    assert _action_failed(
        "❌ Ошибка запуска 89_live_voice.bat: инструменту запрещено: "
        "subprocess.Popen")
    assert _action_failed("СТРАЖ отказал: путь вне дома")
    assert not _action_failed("записала в память: вечерний чай")
    assert not _action_failed("Готово: уши чинены, служба слушает")


def test_орган_fix_ears_в_витрине():
    from core import identity
    names = [n for n, _ in identity.TOOLS]
    assert "fix_ears" in names, " fix_ears нет в TOOLS — мозг о нём не знает"


def test_шов_fix_ears_в_диспетчере():
    src = (ROOT / "core" / "agent.py").read_text(encoding="utf-8-sig")
    assert 'if tool == "fix_ears":' in src, "ветка fix_ears не в _act"
    assert "_asks_permission(ans)" in src, "перехват вопроса не в цикле"
    assert "_action_failed(acted.text)" in src, "провал-не-финал не в цикле"


def test_маршрут_и_кнопка_сброса_кэша():
    import web.app as wa
    client = wa.app.test_client()
    resp = client.post("/api/cache_reset")
    data = resp.get_json()
    assert resp.status_code == 200 and data.get("ok") is True, data
    assert "память_ответов" in data.get("сброшено", {}), data
    page = client.get("/chat").get_data(as_text=True)
    for key in ("КРУГ66", "cache_reset", "hardReload"):
        assert key in page, "страница без: " + key
