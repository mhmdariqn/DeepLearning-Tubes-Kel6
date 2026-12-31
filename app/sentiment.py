"""Layanan inferensi sentimen dengan kontrak output:
{"sentiment": "Negative" | "Positive", "confidence": float (0.0 - 1.0)}.

Mendukung:
- MODEL_BACKEND=mock      -> mode ringan untuk development & unit/integration test
- MODEL_BACKEND=indobert  -> memuat model IndoBERT v2 hasil fine-tuning sekali saat server start
"""
import html
import json
import os
from pathlib import Path
import re

HTML_TAG_RE = re.compile(r"</?[a-zA-Z][^<>]*>")
URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>]+", re.IGNORECASE)
BROKEN_EMOJI_RE = re.compile(r"\?{2,}")
REPEATED_PUNCT_RE = re.compile(r"([!.,?])\1+")
REPEATED_CHAR_RE = re.compile(r"([a-z])\1{2,}")
REDUP_2_RE = re.compile(r"\b([a-z]{3,})2\b")
WORD_RE = re.compile(r"(?<![a-z0-9])[a-z]+(?:-[a-z]+)?(?![a-z0-9])")

DEFAULT_SLANG_PATH = Path(__file__).resolve().parents[1] / "reports" / "slang_dict.json"

NEGATIVE_HINTS = (
    "rusak", "kecewa", "buruk", "jelek", "lama", "lambat", "cacat", "palsu",
    "kurang bagus", "tidak sesuai", "salah kirim", "pecah", "gagal", "parah", "bocor",
)
POSITIVE_HINTS = (
    "bagus", "puas", "cepat", "mantap", "sesuai", "ramah", "aman", "rapi", "terima kasih", "recommended",
)


def load_slang_dict(slang_path: str | Path | None = None) -> dict[str, str]:
    path = Path(slang_path) if slang_path else DEFAULT_SLANG_PATH
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def clean_normalized(text: str, slang_dict: dict[str, str] | None = None) -> str:
    """Pembersihan dan normalisasi bahasa Indonesia informal (identik dengan notebook v2)."""
    text = html.unescape(str(text))
    text = HTML_TAG_RE.sub(" ", text)
    text = URL_RE.sub(" ", text)
    text = text.replace("\ufffd", " ")
    text = text.lower()
    text = BROKEN_EMOJI_RE.sub(" ", text)
    text = REPEATED_PUNCT_RE.sub(r"\1", text)
    text = REPEATED_CHAR_RE.sub(r"\1", text)
    text = REDUP_2_RE.sub(r"\1-\1", text)
    if slang_dict:
        text = WORD_RE.sub(lambda m: slang_dict.get(m.group(0), m.group(0)), text)
    return " ".join(text.split())


class SentimentService:
    def __init__(
        self,
        backend: str = "mock",
        model_dir: str = "models/indobert_sentiment",
        max_length: int = 128,
        slang_path: str | Path | None = None,
    ):
        self.backend = backend.lower().strip()
        self.model_dir = Path(model_dir)
        self.max_length = max_length
        self.slang_dict = load_slang_dict(slang_path)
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
        cleaned = clean_normalized(text, self.slang_dict) or text.strip()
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
        lower = clean_normalized(text, self.slang_dict)
        neg_hits = sum(1 for w in NEGATIVE_HINTS if w in lower)
        pos_hits = sum(1 for w in POSITIVE_HINTS if w in lower)

        if neg_hits > 0 and pos_hits > 0:
            return {"sentiment": "Negative" if neg_hits >= pos_hits else "Positive", "confidence": 0.60}
        if neg_hits > 0:
            return {"sentiment": "Negative", "confidence": 0.88}
        if pos_hits > 0:
            return {"sentiment": "Positive", "confidence": 0.91}
        return {"sentiment": "Positive", "confidence": 0.62}
