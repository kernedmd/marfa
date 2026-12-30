# -*- coding: utf-8 -*-
import json, urllib.request
from pathlib import Path
for p in ("core/voice_id.py", "core/customtools/voice_id.py", "data/voice_ref.npy"):
    print(p, 'exists:', Path(p).exists())
pd = Path('data/patches')
if pd.exists():
    print('patches:', sorted(x.name for x in pd.iterdir())[-6:])
d = json.load(urllib.request.urlopen('http://127.0.0.1:5001/api/dialog/s1796761917015-oo792r8t', timeout=20))
ts = d.get('turns', [])
print('total turns:', len(ts))
for t in ts[-4:]:
    print('---', t.get('role'), '| №', t.get('номер'), '| тип:', t.get('тип', ''))
    print(str(t.get('text', ''))[:280])
sb = Path('logs/selfbuild.jsonl')
if sb.exists():
    print('--- selfbuild tail:')
    for ln in sb.read_text(encoding='utf-8').splitlines()[-3:]:
        print(ln[:180])
