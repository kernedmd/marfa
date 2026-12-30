# -*- coding: utf-8 -*-
import sys, traceback, tempfile, pathlib
sys.path.insert(0, r"C:\Marfa")

from core.dialog import DialogStore
import web.app as webapp
from core.agent import Reply

home = pathlib.Path(tempfile.mkdtemp())

class FakeAgent:
    def handle(self, text, history=None):
        return Reply("ответ Марфы: " + text)

webapp.Agent = lambda: FakeAgent()
webapp.DIALOGS = DialogStore(home / "data" / "dialog")
webapp.app.testing = True          # Flask отдаст исключение, а не 500
client = webapp.app.test_client()
try:
    r = client.post("/api/chat", json={"text": "привет", "session": "diag"})
    print("status:", r.status_code)
    print(r.get_data(as_text=True)[:3000])
except Exception:
    traceback.print_exc()
