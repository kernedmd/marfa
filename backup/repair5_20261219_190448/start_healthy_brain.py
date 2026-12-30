import os
import subprocess
import time
import sys

LLAMA_EXE = r"C:\Marfa\llama.cpp\llama-server.exe"
MODEL = r"C:\Marfa\models\Qwen3-30B-A3B-Q4_K_M.gguf"
FLAGS = ["-m", MODEL, "--host", "127.0.0.1", "--port", "8082", "-ngl", "0", "--temp", "0.3", "--top-p", "0.8", "--top-k", "20", "--min-p", "0.05", "--repeat-penalty", "1.1", "--repeat-last-n", "256", "-c", "8192", "--jinja", "--chat-template-kwargs", '{"enable_thinking":false}']

print("🧹 Убиваем старые процессы...")
subprocess.run(["taskkill", "/F", "/IM", "llama-server.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(2)
print("🧠 Запускаем Мозг...")
subprocess.run([LLAMA_EXE] + FLAGS)
