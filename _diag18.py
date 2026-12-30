# -*- coding: utf-8 -*-
import sys, inspect
sys.path.insert(0, r"C:\Marfa")
from pathlib import Path

out = []

tk = Path(r"C:\Marfa\tests\test_dialog_k58.py").read_text(encoding="utf-8")
i = tk.find("def test_tasks_write_progress_into_live_dialog")
out.append("===== тест целиком =====")
out.append(tk[i:i+2500])

from core import tasks
out.append("===== tasks.step_done =====")
out.append(inspect.getsource(tasks.step_done))
out.append("===== tasks._find / поиск по имени =====")
for nm in dir(tasks):
    if "find" in nm.lower() or "активн" in nm:
        try:
            out.append("---- %s ----" % nm)
            out.append(inspect.getsource(getattr(tasks, nm)))
        except Exception:
            pass

from core.dialog import DialogStore
out.append("===== DialogStore.__init__ =====")
out.append(inspect.getsource(DialogStore.__init__))

from core import memory
out.append("===== Memory._now =====")
out.append(inspect.getsource(memory.Memory._now))
out.append("===== Memory.recent =====")
out.append(inspect.getsource(memory.Memory.recent))

from core import agent
out.append("===== _action_failed =====")
out.append(inspect.getsource(agent._action_failed))
out.append("===== _NO_ARG_TOOLS =====")
out.append(repr(getattr(agent, "_NO_ARG_TOOLS", "НЕТ")))
a_src = Path(r"C:\Marfa\core\agent.py").read_text(encoding="utf-8").splitlines()
out.append("===== agent.py 640-660 =====")
out.append("\n".join(a_src[639:660]))
out.append("===== agent.py 2220-2240 (camera) =====")
out.append("\n".join(a_src[2219:2240]))

Path(r"C:\Marfa\_diag18.txt").write_text("\n".join(out), encoding="utf-8")
print("DONE, строк:", len("\n".join(out).splitlines()))
