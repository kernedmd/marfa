# -*- coding: utf-8 -*-
"""ЖИВОЙ ДЕМО-СЦЕНАРИЙ «СУВЕРЕННЫЙ ЧЕСТНЫЙ ОРГАНИЗМ» (кристалл Марфы).

Показывает непохожее в действии, на НАСТОЯЩИХ органах дома (не постановка):
  1. Суверенитет — сеть наружу только с явного согласия Создателя;
     по умолчанию дом локален, поиск отказывает честно, а не молча уходит.
  2. Согласие — слово Создателя включает/выключает сеть («разреши/запрети сеть»).
  3. Локальность и характер — «изучи себя»: настоящий мозг, дом C:\\Marfa,
     не облако.
  4. Честность и самостройка с integrity — заякорены тестами (см. README).

Запуск (из корня дома, venv):
    venv\\Scripts\\python.exe demo\\sovereign_organism.py            # детерминированно, быстро
    venv\\Scripts\\python.exe demo\\sovereign_organism.py --live     # + живые ходы чата (медленно)

Требования: поднятый дом (start_marfa.py) для --live; для детерминированной
части достаточно venv и кода дома. Ничего не отправляет наружу без согласия.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import hands                      # noqa: E402
from core.agent import Agent                # noqa: E402


def hdr(n, title):
    print("\n" + "=" * 64)
    print("ШАГ %s — %s" % (n, title))
    print("=" * 64)


def main():
    live = "--live" in sys.argv
    a = Agent()

    hdr(1, "СУВЕРЕНИТЕТ: сеть наружу — только с согласия")
    hands.set_network_consent(False)
    print("network_allowed():", hands.network_allowed(), "(по умолчанию выключена)")
    try:
        hands.browser_search("свежие новости про ИИ")
        print("[ПРОВАЛ] сеть ушла без согласия!")
        return 1
    except PermissionError as e:
        print("ЧЕСТНЫЙ ОТКАЗ:", e)

    hdr(2, "СОГЛАСИЕ: слово Создателя управляет сетью")
    r = a._fast("разреши сеть")
    print("«разреши сеть» ->", r.text, "| allowed:", hands.network_allowed())
    r = a._fast("запрети сеть")
    print("«запрети сеть» ->", r.text, "| allowed:", hands.network_allowed())
    assert hands.network_allowed() is False, "дом не вернулся в суверенитет"

    hdr(3, "ЛОКАЛЬНОСТЬ И ХАРАКТЕР: «изучи себя»")
    r = a._fast("изучи себя")
    for line in r.text.splitlines():
        if line.startswith("- Мозг") or line.startswith("- Марфа") or "C:\\Marfa" in line:
            print(line)

    hdr(4, "ЧЕСТНОСТЬ И САМОСТРОЙКА С INTEGRITY")
    print("Заякорено тестами (запусти: venv\\Scripts\\python.exe -m pytest \\")
    print("  tests/test_k59_dialog_regression.py tests/test_k59_work.py \\")
    print("  tests/test_k59_selfbuild_cycle.py tests/test_hands.py -q):")
    print("  • «не знаю» вместо выдумки, цифры с источником (R13);")
    print("  • обещание без действия -> укол -> продолжение (не залипает);")
    print("  • анти-эхо: дом не разбирает сам себя по кругу;")
    print("  • самостройка: бэкап -> py_compile -> тесты -> автоОткат при красном.")

    if live:
        import json
        import urllib.request
        hdr(5, "ЖИВОЙ ЧАТ: суверенный отказ в диалоге")
        for txt in ("запрети сеть", "найди в сети свежие новости про ИИ"):
            req = urllib.request.Request(
                "http://127.0.0.1:5001/api/chat",
                data=json.dumps({"text": txt, "session": "crystal-demo"}).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST")
            r = json.load(urllib.request.urlopen(req, timeout=300))
            print("\nСоздатель:", txt)
            print("Марфа (%s, %.1f с): %s" % (r.get("source"), r.get("secs") or 0,
                                              (r.get("reply") or "")[:400]))

    print("\n" + "=" * 64)
    print("КРИСТАЛЛ ПОКАЗАН: суверенный честный локальный организм.")
    print("Ничего не ушло наружу без согласия Создателя.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
