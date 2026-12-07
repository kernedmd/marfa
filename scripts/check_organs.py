"""check_organs.py - check all organs alive."""
import urllib.request
import socket

def check_http(name, port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as r:
            body = r.read().decode("utf-8", errors="replace")[:100]
            print(f"[OK]   {name} (port {port}): {body}")
    except Exception as e:
        print(f"[FAIL] {name} (port {port}): {type(e).__name__}: {e}")

def check_port(name, port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(2)
    try:
        s.connect(("127.0.0.1", port))
        print(f"[OK]   {name} (port {port}): port open")
    except Exception as e:
        print(f"[FAIL] {name} (port {port}): {type(e).__name__}: {e}")
    finally:
        s.close()

print("=== ORGANS ===")
check_http("eyes", 8083)
check_http("coder", 8085)
check_http("voice_silero", 8084)
check_http("brain", 8082)
print()
print("=== PORTS ===")
for name, port in [("eyes",8083),("coder",8085),("silero",8084),
                    ("brain",8082),("whisper",8086),("embedder",8087),
                    ("web",5001)]:
    check_port(name, port)