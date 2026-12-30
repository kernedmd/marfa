# -*- coding: utf-8 -*-
"""
КРУГ 72 «ОСМОТР», версия 2. Только чтение. Ничего не вживляет.
Находит: вживления к71, шимы, поздние слои, копии брони, иероглифы-мусор.
Дом ищет по нескольким признакам и честно показывает, что видела вокруг.
"""
import json, re, sys
from pathlib import Path
from datetime import datetime

HOUSE_MARKERS_FILES = ("app.py", "agent.py", "config.py", "main.py", "run.py", "bot.py")
HOUSE_MARKERS_DIRS = ("core", "data")

def looks_like_house(p: Path) -> bool:
    has_dir = any((p / d).is_dir() for d in HOUSE_MARKERS_DIRS)
    has_file = any((p / f).is_file() for f in HOUSE_MARKERS_FILES)
    return has_dir and has_file

def find_house() -> Path:
    starts = []
    for s in (Path.cwd(), Path(__file__).resolve().parent):
        if s not in starts:
            starts.append(s)
    seen = []
    for start in starts:
        bases = [start] + list(start.parents)[:4]
        for base in bases:
            if base in seen:
                continue
            seen.append(base)
            if looks_like_house(base):
                return base
        # глубина 1: дом может лежать в подпапке
        for sub in start.iterdir():
            if sub.is_dir() and looks_like_house(sub):
                return sub
    print("ДОМ НЕ НАЙДЕН — не трогаю ничего.")
    print("Я искала папки, где есть хотя бы одна из директорий", HOUSE_MARKERS_DIRS,
          "и хотя бы один файл из", HOUSE_MARKERS_FILES)
    print("Проверенные пути:")
    for s in seen[:12]:
        print("  -", s)
    print("Подскажи мне путь к дому: python marfa_repair_72.py C:\\путь\\к\\дому")
    sys.exit(1)

# Дом можно задать явно первым аргументом
if len(sys.argv) > 1:
    DOM = Path(sys.argv[1]).resolve()
    if not looks_like_house(DOM):
        print("Путь задан, но признаков дома не вижу (см. маркеры в начале файла).")
        sys.exit(1)
else:
    DOM = find_house()

LOG = DOM / "data" / "repair_log.md"
print(f"ДОМ ПРИНЯТ: {DOM}")

def log(text: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%d.%m.%Y %H:%M")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"\n## КРУГ 72 «ОСМОТР» — {stamp}\n{text}\n")

def scan(pattern: str, roots=("core", "data", "agent.py", "app.py", "main.py", "config.py")):
    found = {}
    rx = re.compile(pattern, re.UNICODE)
    for root in roots:
        base = DOM / root
        if base.is_file():
            files = [base]
        elif base.is_dir():
            files = [p for p in sorted(base.rglob("*"))
                     if p.is_file() and p.suffix.lower() in (".py", ".md", ".json")]
        else:
            continue
        for p in files:
            try:
                text = p.read_text(encoding="utf-8-sig")
            except Exception:
                continue
            hits = rx.findall(text)
            if hits:
                found[str(p.relative_to(DOM))] = len(hits)
    return found

def show(title, result):
    s = json.dumps(result, ensure_ascii=False) if result else "— чисто —"
    return f"{title}\n{s}"

def main():
    report = []

    k71 = scan(r"_k71_")
    report.append(show("### 1. Вживления к71 «СВОБОДА» (маркер _k71_)", k71))

    shims = scan(r"def (_прочитать|_записать|_ФАЙЛ)\b")
    report.append(show("### 2. Шимы песочного диалекта (_прочитать/_записать/_ФАЙЛ)", shims))

    layers = scan(r"(ХВОСТ КРУГА\d+|ОРГАНЫ_КРУГА\d+|поздние определения)")
    report.append(show("### 3. Поздние слои в живых органах", layers))

    dialects = scan(r"(def (Log|read_src|write_src)\b|class Armor\b)")
    report.append(show("### 4. Копии брони (диалекты)", dialects))

    garbage = scan(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]")
    report.append(show("### 5. Иероглифы-мусор в живых органах", garbage))

    body = "\n".join(report)
    print(body)
    log(body)
    print(f"\nОтчёт дописан в {LOG}. Дом не тронут ни в чём.")

if __name__ == "__main__":
    main()
