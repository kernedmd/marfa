import json, os
from datetime import date

TOOL_NAME = "praise_log"
TOOL_ABOUT = "книжка радостей"
BASE = r"C:\Marfa"
PRAISE_PATH = os.path.join(BASE, "data", "praise_log.json")

def _load():
    if not os.path.exists(PRAISE_PATH):
        return {"date": str(date.today()), "entries": []}
    with open(PRAISE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def _save(data):
    os.makedirs(os.path.dirname(PRAISE_PATH), exist_ok=True)
    with open(PRAISE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def run(args: dict) -> str:
    data = _load()
    action = args.get("action", "show")
    today = str(date.today())

    # новый день — обнуляем
    if data.get("date") != today:
        data["date"] = today
        data["entries"] = []

    if action == "add":
        text = (args.get("text") or "").strip()
        if not text:
            return "Ошибка: нечего записывать — текст пустой."
        data["entries"].append({"time": args.get("time", ""), "praise": text})
        _save(data)
        return f"Записано: {text}"

    # show по умолчанию
    todays = data.get("entries", [])
    if not todays:
        return f"Книжка радостей — {today}: сегодня ещё никто не получал похвалу."
    lines = [f"Книжка радостей — {today}:"]
    for i, e in enumerate(todays, 1):
        lines.append(f"  {i}. [{e.get('time','?')}] {e['praise']}")
    return "\n".join(lines)
