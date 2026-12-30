import os, subprocess, time, webbrowser
from pathlib import Path

os.system("taskkill /F /IM python.exe ")
os.system("taskkill /F /IM llama-server.exe ")
time.sleep(2)

agent_code = """# -*- coding: utf-8 -*-
from core import config
from core.brain import BrainClient
class Reply:
    def __init__(self, text, source="python"): self.text, self.source = text, source
class Agent:
    def __init__(self): self.brain = BrainClient()
    def handle(self, user_text, reply_to=None):
        try: return Reply(self.brain.ask_json(user_text).get("answer", "Нет ответа"))
        except Exception as e: return Reply(f"Ошибка: {e}", source="fallback")
"""
Path(r"C:\Marfa\core\agent.py").write_text(agent_code, encoding="utf-8")

app_code = """# -*- coding: utf-8 -*-
from flask import Flask, jsonify, request
from core.agent import Agent
from pathlib import Path
app = Flask(__name__)
@app.post("/api/chat")
def api_chat():
    data = request.get_json(force=True, silent=True) or {}
    return jsonify({"reply": Agent().handle(data.get("text", "").strip()).text})
@app.get("/chat")
def chat_page():
    return (Path(__file__).parent / "templates" / "chat.html").read_text(encoding="utf-8")
if __name__ == "__main__": app.run(host="127.0.0.1", port=5001)
"""
Path(r"C:\Marfa\web\app.py").write_text(app_code, encoding="utf-8")

brain_code = """# -*- coding: utf-8 -*-
import json, urllib.request
from core import config
class BrainError(Exception): pass
class BrainClient:
    def __init__(self): self.url = config.BRAIN_URL
    def health(self):
        try:
            with urllib.request.urlopen(self.url + "/health", timeout=5) as r: return r.status == 200
        except Exception: return False
    def ask_json(self, user_text, system_extra=""):
        payload = {"messages": [{"role": "system", "content": "Отвечай ТОЛЬКО валидным JSON."}, {"role": "user", "content": user_text}], "temperature": 0.3, "max_tokens": 1024}
        req = urllib.request.Request(self.url + "/v1/chat/completions", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return json.loads(data["choices"][0]["message"]["content"])
"""
Path(r"C:\Marfa\core\brain.py").write_text(brain_code, encoding="utf-8")
print("Файлы перезаписаны!")

subprocess.Popen(["C:\\Marfa\\llama.cpp\\llama-server.exe", "-m", "C:\\Marfa\\models\\Qwen3-30B-A3B-Q4_K_M.gguf", "--host", "127.0.0.1", "--port", "8082", "-ngl", "0", "--temp", "0.3"], creationflags=subprocess.CREATE_NEW_CONSOLE)
time.sleep(30)
subprocess.Popen(["venv\\Scripts\\python.exe", "-m", "flask", "--app", "web.app", "run", "--host", "127.0.0.1", "--port", "5001"], creationflags=subprocess.CREATE_NEW_CONSOLE)
time.sleep(3)
webbrowser.open("http://127.0.0.1:5001/chat")
print("Готово!")
