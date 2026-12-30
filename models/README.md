# Folder Bobot Model Terlatih

Sesuai ketentuan proyek, file bobot model Deep Learning berukuran besar tidak diunggah ke GitHub.

Letakkan hasil ekspor *fine-tuned* IndoBERT (`save_pretrained`) dari `scripts/train_indobert.py` pada direktori:
```text
models/indobert_sentiment/
```
Lalu ubah konfigurasi `.env` menjadi `MODEL_BACKEND=indobert`.
