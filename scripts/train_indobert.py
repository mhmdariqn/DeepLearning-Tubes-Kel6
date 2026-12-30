"""Fine-tuning model utama IndoBERT (indobenchmark/indobert-base-p1), evaluasi, dan ekspor model.

TODO (Dimas):
- Fine-tune IndoBERT pada split 80/10/10 yang sama dengan baseline (AdamW, lr 2e-5..3e-5, max 5 epoch, early stopping).
- Evaluasi akhir pada test.csv (Macro F1 target >= 0.85, Recall kelas Negative, Confusion Matrix, CPU latency).
- Ekspor model & tokenizer ke models/indobert_sentiment/ dan simpan metrik ke reports/indobert_metrics.json.
"""
