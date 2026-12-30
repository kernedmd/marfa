# -*- coding: utf-8 -*-
import shutil, glob, os
from pathlib import Path
cache = Path(os.path.expanduser("~")) / ".cache/huggingface/hub/models--speechbrain--spkrec-ecapa-voxceleb/snapshots"
snaps = list(cache.glob("*"))
dst = Path("models/ecapa")
dst.mkdir(parents=True, exist_ok=True)
if snaps:
    for f in snaps[0].iterdir():
        if f.is_file():
            shutil.copy(f, dst / f.name)
    print("copied:", [p.name for p in dst.iterdir()])
from speechbrain.inference.speaker import EncoderClassifier
import torch
c = EncoderClassifier.from_hparams(source=str(dst), savedir=str(dst), run_opts={"device": "cpu"})
e = c.encode_batch(torch.randn(1, 16000))
print("ECAPA OK, embedding shape:", tuple(e.shape))
