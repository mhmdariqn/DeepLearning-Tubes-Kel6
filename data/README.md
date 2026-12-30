# Sumber Dataset (PRDECT-ID)

Proyek ini menggunakan dataset publik **PRDECT-ID (Indonesian Product Reviews Dataset)** yang dipublikasikan oleh Sutoyo dkk. (2022) dan tersedia di Kaggle:
* URL Kaggle: https://www.kaggle.com/datasets/jocelyndumlao/prdect-id-indonesian-emotion-classification

## Penempatan File Lokal
Letakkan file CSV asli hasil unduhan Kaggle pada folder `data/` dengan nama:
```text
data/PRDECT-ID Dataset.csv
```
*(File `.csv` di folder ini diabaikan oleh `.gitignore` agar ukuran repositori tetap ringan.)*

## Kolom Utama yang Digunakan
* `Customer Review` — teks ulasan produk berbahasa Indonesia.
* `Sentiment` — label target biner (`Positive` / `Negative`).
