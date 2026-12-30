# core/emotion.py — сенсор эмоций текста (rubert-tiny2-cedr).
# Модуль написан кодером Марфы (патч 0019). Средовая совместимость —
# архитектор 29.12.2026: абсолютный путь к локальной модели (офлайн,
# суверенитет), float32 на CPU, маппинг по id2label (а не по порядку ключей).
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

_MODEL_DIR = str(Path(__file__).resolve().parent.parent / "models" / "rubert-cedr")


class EmotionModel:
    _instance = None

    @staticmethod
    def get_instance():
        if EmotionModel._instance is None:
            EmotionModel._instance = EmotionModel()
        return EmotionModel._instance

    def __init__(self):
        self.model = AutoModelForSequenceClassification.from_pretrained(
            _MODEL_DIR, dtype=torch.float32, use_kernels=False)
        self.tokenizer = AutoTokenizer.from_pretrained(_MODEL_DIR)
        self.id2label = {int(k): v for k, v in self.model.config.id2label.items()}

    def predict(self, text):
        if not text.strip():
            return 'no_emotion'
        inputs = self.tokenizer(text, truncation=True, max_length=128, return_tensors='pt')
        with torch.no_grad():
            outputs = self.model(**inputs)
        logits = outputs.logits
        predicted_label = int(torch.argmax(logits, dim=1).item())
        return self.id2label.get(predicted_label, "no_emotion")

def sense(text):
    emotion_model = EmotionModel.get_instance()
    return emotion_model.predict(text)
