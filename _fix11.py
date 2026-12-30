# -*- coding: utf-8 -*-
from pathlib import Path
import ast

# 1. repair.py: str(p) -> p.as_posix() в промпте кодера
p = Path(r"C:\Marfa\core\repair.py")
s = p.read_text(encoding="utf-8")
orig = s

old = 'ЦЕЛЬ (НОВЫЙ ФАЙЛ): " + str(p) +'
new = 'ЦЕЛЬ (НОВЫЙ ФАЙЛ): " + p.as_posix() +'

if old in s:
    s = s.replace(old, new, 1)
    print("OK: repair.py prompt path -> as_posix")
elif new in s:
    print("OK: repair.py уже as_posix")
else:
    print("!! repair.py: шаблон не найден — пришли строку с 'ЦЕЛЬ (НОВЫЙ ФАЙЛ)'")

if s != orig:
    ast.parse(s)
    p.with_suffix(".py.bak11").write_text(orig, encoding="utf-8")
    p.write_text(s, encoding="utf-8")
    print("repair.py записан, бэкап repair.py.bak11")

# 2. тест: 4 бэкслэша -> 2 (в строке останется один '\')
t = Path(r"C:\Marfa\tests\test_coder_freedom.py")
ts = t.read_text(encoding="utf-8")
orig_ts = ts

if r'core\\\\voice.py' in ts:
    ts = ts.replace(r'core\\\\voice.py', r'core\\voice.py')
    print("OK: test: backslash 4 -> 2")

if ts != orig_ts:
    ast.parse(ts)
    t.with_suffix(".py.bak11").write_text(orig_ts, encoding="utf-8")
    t.write_text(ts, encoding="utf-8")
    print("test записан, бэкап test_coder_freedom.py.bak11")

print("DONE")
