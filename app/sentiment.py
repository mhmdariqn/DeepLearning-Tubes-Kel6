"""Layanan inferensi sentimen dengan kontrak output:
{"sentiment": "Negative" | "Positive", "confidence": float (0.0 - 1.0)}.

Mendukung:
- MODEL_BACKEND=mock      -> mode ringan untuk development & unit/integration test
- MODEL_BACKEND=indobert  -> memuat model IndoBERT hasil fine-tuning sekali saat server start
"""
from html import unescape
import os
from pathlib import Path
import re

HTML_TAG = re.compile(r"</?[a-zA-Z][^<>]*>")
URL_PATTERN = re.compile(r"(?:https?://|www\.)[^\s<>]+", re.IGNORECASE)


def clean_review(text: str) -> str:
    """Samakan pembersihan ringan dengan scripts/prepare_dataset.py."""
    text = HTML_TAG.sub(" ", unescape(text))
    text = URL_PATTERN.sub(" ", text)
    return " ".join(text.lower().split())


NEGATIVE_HINTS = (
    "rusak", "kecewa", "buruk", "jelek", "lama", "lambat", "cacat", "palsu",
    "kurang bagus", "tidak sesuai", "salah kirim", "pecah", "gagal", "parah", "bocor",
)
POSITIVE_HINTS = (
    "bagus", "puas", "cepat", "mantap", "sesuai", "ramah", "aman", "rapi", "terima kasih", "recommended",
)


class SentimentService:
    def __init__(
        self,
        backend: str = "mock",
        model_dir: str = "models/indobert_sentiment",
        max_length: int = 128,
    ):
        self.backend = backend.lower().strip()
        self.model_dir = Path(model_dir)
        self.max_length = max_length
        self.tokenizer = None
        self.model = None
        self._torch = None

        if self.backend == "indobert":
            self._load_indobert()

    def _load_indobert(self) -> None:
        if not self.model_dir.exists():
            raise FileNotFoundError(
                f"Folder model IndoBERT tidak ditemukan di '{self.model_dir}'. "
                "Letakkan hasil ekspor model dari Dimas atau gunakan MODEL_BACKEND=mock di .env."
            )
        os.environ.setdefault("USE_TF", "0")
        os.environ.setdefault("USE_TORCH", "1")
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self._torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(str(self.model_dir))
        self.model = AutoModelForSequenceClassification.from_pretrained(str(self.model_dir))
        self.model.eval()

    def predict(self, text: str) -> dict:
        if self.backend == "indobert" and self.model is not None and self.tokenizer is not None:
            return self._predict_indobert(text)
        return self._predict_mock(text)

    def _predict_indobert(self, text: str) -> dict:
        cleaned = clean_review(text) or text.strip()
        inputs = self.tokenizer(
            cleaned,
            return_tensors="pt",
            truncation=True,
            padding=True,
            max_length=self.max_length,
        )
        with self._torch.no_grad():
            logits = self.model(**inputs).logits
            probs = self._torch.softmax(logits, dim=-1)[0]
            pred_idx = int(self._torch.argmax(probs).item())
            confidence = float(probs[pred_idx].item())

        id2label = getattr(self.model.config, "id2label", {0: "Negative", 1: "Positive"})
        raw_label = str(id2label.get(pred_idx, "Negative"))
        sentiment = "Positive" if raw_label.lower().startswith("pos") else "Negative"
        return {"sentiment": sentiment, "confidence": round(confidence, 4)}

    def _predict_mock(self, text: str) -> dict:
        lower = text.lower()
        neg_hits = sum(1 for w in NEGATIVE_HINTS if w in lower)
        pos_hits = sum(1 for w in POSITIVE_HINTS if w in lower)

        if neg_hits > 0 and pos_hits > 0:
            # Sentimen campuran -> confidence rendah agar masuk peninjauan admin (MEDIUM)
            return {"sentiment": "Negative" if neg_hits >= pos_hits else "Positive", "confidence": 0.60}
        if neg_hits > 0:
            return {"sentiment": "Negative", "confidence": 0.88}
        if pos_hits > 0:
            return {"sentiment": "Positive", "confidence": 0.91}
        # Pesan netral/sopan tanpa kata kunci kuat -> confidence di bawah 0.75
        return {"sentiment": "Positive", "confidence": 0.62}
