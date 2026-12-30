# Laporan Evaluasi & Bukti Pengujian

Folder ini digunakan untuk menyimpan luaran eksperimen dan dokumentasi pendukung BAB IV Laporan Akhir:
1. Hasil audit data mentah vs bersih (`audit_summary.json`).
2. Hasil evaluasi model pembanding *baseline* TF-IDF + Logistic Regression (`baseline_metrics.json`).
3. Hasil evaluasi *fine-tuned* IndoBERT (Macro F1, Accuracy, Precision/Recall per kelas, Confusion Matrix, dan *latency* CPU).
4. Dokumentasi hasil uji 4 skenario demo *end-to-end* (pembayaran ganda sopan, keluhan ringan, ulasan campuran, dan apresiasi positif).

## Reproduksi eksperimen sentimen

Jalankan perintah berikut dari root repositori setelah CSV tersedia di `data/`.
Pelatihan IndoBERT memerlukan checkout yang sudah memuat implementasi
`app.sentiment.SentimentService` dan `app.triage.determine_priority`.

```powershell
python scripts/audit_dataset.py
python scripts/prepare_dataset.py
python scripts/train_baseline.py
python scripts/train_indobert.py --device cpu
```

Gunakan PyTorch 2.6 atau lebih baru untuk membaca bobot pralatih IndoBERT versi
resmi. Eksperimen lokal menggunakan PyTorch 2.8.0 dan Transformers 4.57.3.
Kedua laporan model mencatat hash dari ketiga CSV hasil pembagian agar data uji
yang dipakai dapat dibandingkan.

Analisis ambang menggunakan prediksi data validasi dan fungsi triase backend.
Rekomendasi ambang menekan antrean HIGH dan MEDIUM tanpa menambah jumlah
prediksi salah yang diarahkan ke LOW dibandingkan ambang awal 0,75. Angka ini
menggambarkan perilaku triase pada data validasi PRDECT-ID. Laporan juga
mencatat latensi batch satu pada CPU, termasuk tokenisasi, inferensi, dan
pemformatan hasil oleh `SentimentService`.
