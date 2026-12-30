# -*- coding: utf-8 -*-
from pathlib import Path
import ast

# 1. repair.py — путь в промпт через POSIX
p = Path(r"C:\Marfa\core\repair.py")
s = p.read_text(encoding="utf-8")
orig = s
s = s.replace('% (p, config.CODER_NEW_MODULE_LINES)',
              '% (p.as_posix(), config.CODER_NEW_MODULE_LINES)')
s = s.replace('"ЦЕЛЬ (НОВЫЙ ФАЙЛ): " + str(p) +',
              '"ЦЕЛЬ (НОВЫЙ ФАЙЛ): " + p.as_posix() +')
if s != orig:
    ast.parse(s)
    p.with_suffix(".py.bak10").write_text(orig, encoding="utf-8")
    p.write_text(s, encoding="utf-8")
    print("OK: repair.py — posix путь")
else:
    print("!! repair.py не изменён (маркеры не найдены)")

# 2. test fixture — write_bytes вместо write_text
t = Path(r"C:\Marfa\tests\test_coder_freedom.py")
ts = t.read_text(encoding="utf-8")
old_block = '''    (d / target.name).write_text(code, encoding="utf-8")
    (d / "meta.json").write_text(json.dumps({
        "target": str(target), "file_name": target.name,
        "requirement": req, "applied": False,
        "sha256": hashlib.sha256(code.encode("utf-8")).hexdigest()},
        ensure_ascii=False), encoding="utf-8")'''
new_block = '''    (d / target.name).write_bytes(code.encode("utf-8"))
    meta = {
        "target": str(target), "file_name": target.name,
        "requirement": req, "applied": False,
        "sha256": hashlib.sha256(code.encode("utf-8")).hexdigest()}
    (d / "meta.json").write_bytes(json.dumps(meta, ensure_ascii=False).encode("utf-8"))'''
if old_block in ts:
    ts = ts.replace(old_block, new_block, 1)
    ast.parse(ts)
    t.with_suffix(".py.bak10").write_text(t.read_text(encoding="utf-8"), encoding="utf-8")
    t.write_text(ts, encoding="utf-8")
    print("OK: test fixture — write_bytes")
else:
    print("!! блок _raw_patch_dir не найден — тест не тронут")