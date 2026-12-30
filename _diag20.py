# -*- coding: utf-8 -*-
import sys, inspect, re
sys.path.insert(0, r"C:\Marfa")
from pathlib import Path

out = []
t = Path(r"C:\Marfa\tests\test_dialog_k58.py").read_text(encoding="utf-8")
for имя in ("test_chat_roundtrip_numbers_and_reply_to",
            "test_api_dialog_exposes_fields",
            "test_stream_final_carries_numbers",
            "test_invalid_reply_to_is_ignored",
            "test_tasks_write_progress_into_live_dialog"):
    i = t.find("def " + имя)
    if i >= 0:
        j = t.find("\ndef ", i + 1)
        out.append("===== %s =====" % имя)
        out.append(t[i:j if j > 0 else len(t)])

out.append("===== sleep/timeout в tests/ =====")
for p in Path(r"C:\Marfa\tests").glob("*.py"):
    for n, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if re.search(r"sleep\s*\(|timeout\s*=|TIMEOUT|wait", ln):
            out.append("%s:%d: %s" % (p.name, n, ln.strip()[:120]))

from core import brain
out.append("===== brain.py (первые 6000 знаков) =====")
out.append(Path(r"C:\Marfa\core\brain.py").read_text(encoding="utf-8")[:6000])

Path(r"C:\Marfa\_diag20.txt").write_text("\n".join(out), encoding="utf-8")
print("DONE, строк:", len("\n".join(out).splitlines()))
