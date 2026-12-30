# core/voice_id.py — идентификация голоса Создателя на ECAPA (speechbrain).
# Дизайн класса — Марфа (патч 0018). Средовая совместимость (speechbrain 1.1.2:
# inference.speaker вместо удалённого pretrained; локальный снапшот models/ecapa
# вместо сети — суверенитет) — архитектор, 29.12.2026.

import json
from pathlib import Path

import numpy as np

_HOME = Path(__file__).resolve().parent.parent
_MODEL_DIR = _HOME / "models" / "ecapa"
_REF_PATH = _HOME / "data" / "voice_ref.npy"
_META_PATH = _HOME / "data" / "voice_ref.json"
_TARGET_SR = 16000
COSINE_THRESHOLD = 0.25


class VoiceIdentifier:
    """Голосовой отпечаток: enroll(wav) -> эталон, verify(wav) -> косинус,
    is_creator(wav) -> bool. Ленивая загрузка локальной ECAPA-модели."""

    def __init__(self, model_dir=None, ref_path=None):
        self.model_dir = Path(model_dir) if model_dir else _MODEL_DIR
        self.ref_path = Path(ref_path) if ref_path else _REF_PATH
        self.meta_path = self.ref_path.with_suffix(".json")
        self._model = None

    def _load(self):
        if self._model is not None:
            return self._model
        from speechbrain.inference.speaker import SpeakerRecognition
        self._model = SpeakerRecognition.from_hparams(
            source=str(self.model_dir), savedir=str(self.model_dir))
        return self._model

    def _embed(self, wav_path):
        import soundfile as sf
        import torch
        import torchaudio
        data, sr = sf.read(str(wav_path), dtype="float32")
        if data.ndim > 1:
            data = data.mean(1)  # моно
        wav = torch.from_numpy(data)
        if sr != _TARGET_SR:
            wav = torchaudio.functional.resample(wav, sr, _TARGET_SR)
        model = self._load()
        with torch.no_grad():
            emb = model.encode_batch(wav.unsqueeze(0))
        return emb.squeeze(0).squeeze(0).cpu().numpy()

    def enroll(self, wav_path):
        """Записать эталонный отпечаток голоса (Создателя)."""
        emb = self._embed(wav_path)
        self.ref_path.parent.mkdir(parents=True, exist_ok=True)
        np.save(self.ref_path, emb)
        self.meta_path.write_text(json.dumps(
            {"source": str(wav_path), "shape": list(emb.shape)},
            ensure_ascii=False), encoding="utf-8")
        return emb

    def verify(self, wav_path):
        """Косинусная близость к эталону (float)."""
        if not self.ref_path.exists():
            raise FileNotFoundError("Эталон не записан. Вызови enroll() сначала.")
        ref = np.load(self.ref_path)
        emb = self._embed(wav_path)
        denom = (np.linalg.norm(ref) * np.linalg.norm(emb)) or 1.0
        return float(np.dot(ref, emb) / denom)

    def is_creator(self, wav_path, threshold=COSINE_THRESHOLD):
        return self.verify(wav_path) >= threshold


def default():
    return VoiceIdentifier()
