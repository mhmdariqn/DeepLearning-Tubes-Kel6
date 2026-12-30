"""Layanan inferensi model sentimen (IndoBERT / Mock untuk development).

TODO (Ariq & Dimas):
- Implementasikan SentimentService dengan kontrak output:
  {"sentiment": "Negative" | "Positive", "confidence": float}
- Muat model IndoBERT sekali saat server dijalankan (mode MODEL_BACKEND=indobert).
"""
