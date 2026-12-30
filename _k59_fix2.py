# -*- coding: utf-8 -*-
"""КРУГ 59, фикс-пакет 2: (1) чинит битые байты в core/selfbuild.py
(строка 821 — «самоправка» в log_event: каждая автоправка писала битое
имя события в журнал), (2) доснимает источники конвейера для теста
рабочего контура."""
import ast
import json
import re
from pathlib import Path

HOME = Path(r"C:\Marfa")

# ---- 1. битые байты в selfbuild.py ----
p = HOME / "core" / "selfbuild.py"
raw = p.read_bytes()
lines = raw.splitlines(keepends=True)
out = []
cured = []
for i, lb in enumerate(lines, 1):
    try:
        lb.decode("utf-8")
        out.append(lb)
        continue
    except UnicodeDecodeError:
        dec = re.sub(r"самопра\ufffd+ка", "самоправка",
                     lb.decode("utf-8", errors="replace"))
        if "\ufffd" in dec:
            dec = dec.replace("\ufffd", "")
            print("!! строка %d: остались битые байты вне шаблона — стёрты" % i)
        cured.append(i)
        out.append(dec.encode("utf-8"))
if cured:
    text = b"".join(out).decode("utf-8")
    ast.parse(text)
    p.with_suffix(".py.bak12").write_bytes(raw)
    p.write_bytes(b"".join(out))
    print("OK: selfbuild.py вылечены строки %s (бэкап .bak12)" % cured)
    bad = [i for i, l in enumerate(text.splitlines(), 1) if "\ufffd" in l]
    print("осталось битых строк в файле: %d%s" % (len(bad), bad[:10]))
else:
    print("OK: selfbuild.py битых байтов нет")


# ---- 2. источники конвейера ----
def grab(path, names):
    ls = path.read_text(encoding="utf-8", errors="replace").splitlines()
    tops = [i for i, l in enumerate(ls) if l.startswith(("def ", "class "))]
    chunks = []
    for name in names:
        for j, i in enumerate(tops):
            if ls[i].startswith(("def %s(" % name, "class %s" % name)):
                end = tops[j + 1] if j + 1 < len(tops) else len(ls)
                chunks.append("=== %s :: %s (строки %d-%d) ==="
                              % (path.name, name, i + 1, end))
                chunks.extend(ls[i:end])
                break
        else:
            chunks.append("=== %s :: %s — НЕ НАЙДЕНА ===" % (path.name, name))
    return chunks


chunks = grab(HOME / "core" / "selfbuild.py",
              ["claim_top_weak_spot", "close_weak_spot", "begin_cycle",
               "can_work", "set_mode", "_queue_add"])
chunks += grab(HOME / "core" / "repair.py",
               ["make_patch", "self_apply", "self_write_resolution"])
(HOME / "diag_k59_funcs.txt").write_text("\n".join(chunks), encoding="utf-8")
print("OK: diag_k59_funcs.txt записан")

try:
    q = json.loads((HOME / "data" / "selfbuild_queue.json")
                   .read_text(encoding="utf-8-sig"))
    print("очередь: %d записей, открыто: %d"
          % (len(q), sum(1 for x in q if x.get("статус") == "открыто")))
except FileNotFoundError:
    print("!! очередь не найдена")
print("DONE")
