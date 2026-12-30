# -*- coding: utf-8 -*-
import traceback
from core.agent import Agent

a = Agent()
try:
    r = a.handle("ты тут?")
    print("OK:", r.source, r.tool_used)
    print("TEXT:", r.text[:300])
except Exception:
    traceback.print_exc()