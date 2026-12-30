# Sistem Klasifikasi Sentimen Ulasan Pelanggan & Auto-Ticketing CS Berbasis Deep Learning

Mini Project Tugas Besar Mata Kuliah Pengantar Deep Learning — **Kelompok 6** (S1 Sistem Informasi, Universitas Telkom).

## Pembagian Tugas Tim
| Anggota | Peran | Direktori / Modul Utama |
| :--- | :--- | :--- |
| **Dimas** | Data & Modeling | `data/`, `scripts/`, `reports/` |
| **Ariq** | Backend & Integrasi Model | `run.py`, `app/{__init__,database,sentiment,triage,routes}.py`, `tests/` |
| **Ai** | Frontend Pelanggan | `app/templates/{index,status}.html`, `app/static/js/customer.js` |
| **Abdul** | Frontend Admin Dashboard | `app/templates/admin.html`, `app/static/js/admin.js` |

## Ringkasan Proyek
Aplikasi web *end-to-end* (Flask + SQLite + HTML/Tailwind/Chart.js) yang menggunakan model **Fine-Tuned IndoBERT** pada dataset **PRDECT-ID** untuk mengklasifikasikan sentimen ulasan pelanggan, menerapkan aturan prioritas tiket otomatis (*auto-triaging*), serta menyediakan alur penanganan tiket oleh Admin CS (*Human-in-the-Loop*) hingga pemantauan balasan resmi oleh pelanggan.

## Struktur Repositori
```text
implementasi/
├── run.py                      # Entry point menjalankan server Flask
├── requirements.txt            # Dependensi aplikasi web, audit, dan baseline
├── requirements-indobert.txt   # Dependensi tambahan untuk fine-tuning IndoBERT
├── .env.example                # Contoh konfigurasi lokal
├── data/                       # Dataset PRDECT-ID (CSV di-.gitignore)
├── models/                     # Folder ekspor bobot IndoBERT (di-.gitignore)
├── scripts/                    # Skrip data & pelatihan model (audit, prep, baseline, IndoBERT)
├── app/                        # Aplikasi web Flask (Backend API + Frontend 3 halaman)
├── tests/                      # Unit & integration tests (triage + alur tiket end-to-end)
└── reports/                    # Hasil audit, evaluasi model, dan skenario demo
```

## Cara Menjalankan Aplikasi (Mode Lokal)

### 1. Siapkan Virtual Environment & Instal Dependensi
```bash
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```
*(Untuk menjalankan inferensi model IndoBERT asli atau pelatihan ulang, instal juga `pip install -r requirements-indobert.txt`.)*

### 2. Konfigurasi Environment
Salin `.env.example` menjadi `.env` lalu sesuaikan nilainya:
```bash
copy .env.example .env
```
* Gunakan `MODEL_BACKEND=mock` untuk pengujian cepat tanpa bobot IndoBERT.
* Ubah ke `MODEL_BACKEND=indobert` setelah hasil ekspor model diletakkan di `models/indobert_sentiment/`.

### 3. Jalankan Server Flask
```bash
python run.py
```
Buka di browser:
* **Halaman Input Ulasan Pelanggan:** `http://127.0.0.1:5000/`
* **Halaman Cek Status Tiket:** `http://127.0.0.1:5000/status`
* **Dashboard Admin CS:** `http://127.0.0.1:5000/admin` (password sesuai `ADMIN_PASSWORD` di `.env`)

## Cara Menjalankan Pengujian Otomatis
```bash
pytest -v
```

## Cara Mereproduksi & Mengekspor Model IndoBERT
Sesuai ketentuan proyek, file bobot model berukuran besar tidak diunggah ke repositori GitHub. Untuk menghasilkan ulang bobot model:
1. Unduh dataset **PRDECT-ID** (lihat `data/README.md`).
2. Jalankan pembersihan & pembagian data:
   ```bash
   python scripts/prepare_dataset.py
   ```
3. Jalankan pelatihan baseline (pembanding):
   ```bash
   python scripts/train_baseline.py
   ```
4. Jalankan *fine-tuning* dan ekspor IndoBERT (disarankan di GPU / Google Colab):
   ```bash
   python scripts/train_indobert.py
   ```
Model akan tersimpan otomatis ke `models/indobert_sentiment/`.

## Alur Demo End-to-End
1. Pelanggan mengisi ulasan/keluhan pada `/` dan menerima **Nomor Tiket** (mis. `TKT-2026-0001`).
2. Backend menjalankan inferensi sentimen + aturan prioritas (`HIGH`, `MEDIUM`, `LOW`) dan menyimpan ke SQLite.
3. Admin CS login di `/admin`, melihat antrean tiket terurut prioritas dan grafik sentimen, lalu mengubah status/prioritas, menulis balasan resmi, serta dapat mengoreksi label sentimen (*Human-in-the-Loop*).
4. Pelanggan membuka `/status`, memasukkan Nomor Tiket, dan melihat status terbaru beserta balasan resmi CS.
