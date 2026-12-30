# PRD Frontend — Sistem Klasifikasi Sentimen Ulasan Pelanggan & Auto-Ticketing CS

**Proyek:** Mini Project Deep Learning — Kelompok 6 (S1 Sistem Informasi, Universitas Telkom)  
**Target Pembaca:** **Ai** (FE Pelanggan) & **Abdul** (FE Admin Dashboard)  
**Basis Branch:** `Integrasi_BEXMODEL` *(Backend Flask + SQLite + Model IndoBERT sudah siap di branch ini)*

---

## 1. Tujuan & Ruang Lingkup Frontend
Membangun antarmuka web **3 halaman** berbasis **HTML + Tailwind CSS (CDN) + Chart.js (CDN) + Vanilla JavaScript (`fetch`)** yang langsung dilayani oleh Flask (non-Streamlit) untuk mewujudkan alur bisnis *end-to-end*:
1. Pelanggan mengirim ulasan/keluhan produk dan langsung menerima **Nomor Tiket**.
2. Admin CS memantau antrean tiket yang sudah otomatis terklasifikasi & terurut prioritas (`HIGH` → `MEDIUM` → `LOW`), melihat KPI/grafik sentimen, mengubah status/prioritas, menulis balasan resmi, serta melakukan koreksi sentimen (*Human-in-the-Loop*).
3. Pelanggan mengecek status tiket dan membaca balasan resmi dari tim CS.

---

## 2. Pembagian Tugas & Batas File (Anti *Merge Conflict*)

| PIC | Peran | Branch Kerja | File yang Dikerjakan |
| :--- | :--- | :--- | :--- |
| **Ai** | FE Pelanggan | `feat/fe-customer` *(atau `Ai_Branch`)* | `app/templates/index.html`, `app/templates/status.html`, `app/static/js/customer.js` |
| **Abdul** | FE Admin Dashboard | `feat/fe-admin` *(atau `Abdul_Branch`)* | `app/templates/admin.html`, `app/static/js/admin.js`, `app/static/js/app.js`, `app/static/css/custom.css` |

> **Aturan Penting:** Jangan mengubah file backend (`app/*.py`, `run.py`, `scripts/`, `tests/`). Semua komunikasi data cukup menggunakan 5 *endpoint* REST API di bawah.

---

## 3. Panduan Desain Visual Bersama (*Design System*)
Agar ketiga halaman terlihat seperti satu aplikasi utuh, gunakan standar Tailwind CSS berikut:
* **CDN Wajib:**
  * Tailwind CSS: `<script src="https://cdn.tailwindcss.com"></script>`
  * Chart.js *(khusus `admin.html`)*: `<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>`
* **Palet Warna:**
  * Latar halaman: `bg-slate-50`, teks utama: `text-slate-800` / `text-slate-900`.
  * Kartu (*card*): `bg-white rounded-xl shadow-sm border border-slate-200`.
  * Warna aksi utama (*primary button/link*): `indigo-600` (hover `indigo-700`).
* **Warna Badge (dikelola bersama di `app/static/js/app.js`):**
  * **Prioritas:** `HIGH` = merah (`bg-red-100 text-red-700`), `MEDIUM` = kuning (`bg-amber-100 text-amber-800`), `LOW` = hijau (`bg-emerald-100 text-emerald-700`).
  * **Status:** `Open` = abu-abu (`bg-slate-200 text-slate-700`), `In Progress` = biru (`bg-blue-100 text-blue-700`), `Resolved` = hijau (`bg-emerald-100 text-emerald-700`).
* **Navbar Seragam (di semua 3 halaman):**
  * Judul/Logo kiri: `CS Auto-Ticketing AI` (link ke `/`).
  * Menu kanan: `Kirim Ulasan` (`/`), `Cek Status Tiket` (`/status`), `Dashboard Admin` (`/admin`).

---

## 4. Spesifikasi Fungsional per Halaman

### 4.1 Halaman Pelanggan — Input Ulasan (`app/templates/index.html`) — *PIC: Ai*
* **Elemen Form (semua wajib diisi):**
  1. `nama` — Nama Pelanggan (*text input*)
  2. `no_pesanan` — Nomor Pesanan (*text input*, contoh `INV-2026-8812`)
  3. `produk` — Nama Produk (*text input*)
  4. `isi_ulasan` — Isi Ulasan / Keluhan (*textarea*, minimal 4 baris)
* **Perilaku UI:**
  * Saat tombol **Kirim Ulasan & Buat Tiket** diklik → *disable* tombol & tampilkan teks *"Memproses..."*.
  * Panggil `POST /api/tickets`.
  * **Jika sukses (`201`):** Tampilkan kartu konfirmasi hijau berisi **`ticket_no`** (font *monospace* tebal), tombol **Salin Nomor Tiket**, dan tautan langsung **`Cek Status Tiket →`** yang mengarah ke `/status?ticket={ticket_no}`, lalu reset form.
  * **Jika gagal (`400` / error jaringan):** Tampilkan kotak pesan error merah yang jelas tanpa menghapus isian pengguna.

### 4.2 Halaman Pelanggan — Cek Status Tiket (`app/templates/status.html`) — *PIC: Ai*
* **Elemen Utama:**
  * Form pencarian 1 baris: input Nomor Tiket (`TKT-2026-0001`) + tombol **Cari Tiket**.
  * **Auto-load dari URL:** Jika halaman dibuka dengan parameter `?ticket=TKT-2026-0001`, otomatis isi kolom pencarian dan langsung panggil `GET /api/tickets/{ticket_no}`.
* **Tampilan Kartu Hasil (`200`):**
  * Nomor Tiket (`ticket_no`) + Badge Status (`Open` / `In Progress` / `Resolved`).
  * Nama Produk (`produk`) dan waktu pembaruan terakhir (`updated_at`).
  * Kotak **Balasan Resmi Customer Service (`balasan_cs`)** — jika `balasan_cs` masih `null`, tampilkan pesan default: *"Tiket Anda sedang dalam antrean peninjauan oleh tim Customer Service."*
* **Jika tidak ditemukan (`404`):** Tampilkan kotak pesan *"Nomor tiket tidak ditemukan. Periksa kembali kode tiket Anda."*

### 4.3 Halaman Admin CS — Dashboard (`app/templates/admin.html`) — *PIC: Abdul*
* **A. Panel Login Admin:**
  * Sebelum terautentikasi, tampilkan form kata sandi admin (simpan di `sessionStorage` setelah valid) + tombol **Masuk**.
  * Validasi dilakukan dengan memanggil `GET /api/admin/stats` memakai header `X-Admin-Password`. Jika `401`, tampilkan pesan *"Kata sandi admin salah."*
  * Sediakan tombol **Keluar (Logout)** di navbar yang menghapus `sessionStorage` dan mengembalikan tampilan ke form login.
* **B. Ringkasan KPI & Grafik Sentimen (dari `GET /api/admin/stats`):**
  * **Kartu 1:** Total Tiket Masuk (`total_tickets`).
  * **Kartu 2:** Tiket `HIGH PRIORITY` Aktif (`high_priority_active`, highlight merah).
  * **Kartu 3:** Persentase Sentimen Negatif (`negative_percentage`%).
  * **Grafik (`Chart.js` Doughnut/Pie):** Proporsi `negative_count` (merah) vs `positive_count` (hijau).
* **C. Filter & Tabel Antrean Tiket (dari `GET /api/admin/tickets`):**
  * 3 *dropdown* filter yang langsung memicu *reload* data: **Prioritas** (`HIGH`, `MEDIUM`, `LOW`), **Status** (`Open`, `In Progress`, `Resolved`), dan **Sentimen** (`Negative`, `Positive`), plus tombol **Muat Ulang**.
  * Kolom tabel: `No. Tiket`, `Pelanggan & Produk`, `Isi Ulasan` (ringkas + *tooltip* teks penuh), `Prediksi AI` (tampilkan sentimen efektif + persentase `confidence`, plus label kecil *"Dikoreksi CS"* bila `sentimen_koreksi` terisi), `Prioritas` (badge warna), `Status` (badge warna), dan tombol **Kelola**.
* **D. Modal / Panel Kelola Tiket (kirim ke `PATCH /api/admin/tickets/{ticket_no}`):**
  * Tampilkan teks ulasan lengkap dan info **Prediksi Awal AI** (`sentimen_prediksi` + `confidence` — *read-only*, sebagai jejak audit).
  * Input yang bisa diubah admin:
    1. **Prioritas:** `HIGH` / `MEDIUM` / `LOW`
    2. **Status:** `Open` / `In Progress` / `Resolved`
    3. **Koreksi Sentimen (HITL):** `""` (Sesuai AI) / `Negative` / `Positive`
    4. **Balasan Resmi CS:** *textarea*
  * Setelah klik **Simpan Perubahan**, tutup modal dan muat ulang tabel + KPI/grafik secara otomatis.

---

## 5. Kontrak REST API (Backend Flask)

### 5.1 `POST /api/tickets` *(Publik)*
* **Request Body (JSON):**
  ```json
  {
    "nama": "Siti",
    "no_pesanan": "INV-101",
    "produk": "Earbuds Pro",
    "isi_ulasan": "Mohon bantu, saldo terpotong dua kali saat checkout."
  }
  ```
* **Response `201 Created`:**
  ```json
  {
    "ticket_no": "TKT-2026-0001",
    "status": "Open",
    "message": "Ulasan berhasil diterima dan tiket telah dibuat."
  }
  ```

### 5.2 `GET /api/tickets/{ticket_no}` *(Publik)*
* **Response `200 OK`:**
  ```json
  {
    "ticket_no": "TKT-2026-0001",
    "produk": "Earbuds Pro",
    "status": "Resolved",
    "balasan_cs": "Dana kelebihan sudah kami kembalikan ke saldo Anda.",
    "created_at": "2026-12-30T19:00:00+07:00",
    "updated_at": "2026-12-30T19:10:00+07:00"
  }
  ```

### 5.3 `GET /api/admin/tickets` *(Admin — wajib header `X-Admin-Password`)*
* **Query Opsional:** `?status=Open&sentiment=Negative&priority=HIGH`
* **Response `200 OK`:** `{"tickets": [ { ...seluruh kolom tabel tickets... } ]}` *(sudah diurutkan `HIGH` → `MEDIUM` → `LOW`)*

### 5.4 `PATCH /api/admin/tickets/{ticket_no}` *(Admin — wajib header `X-Admin-Password`)*
* **Request Body (JSON):**
  ```json
  {
    "status": "Resolved",
    "prioritas": "HIGH",
    "balasan_cs": "Dana kelebihan sudah kami kembalikan.",
    "sentimen_koreksi": "Negative"
  }
  ```
* **Response `200 OK`:** `{"ticket": { ...tiket terbaru... }}`

### 5.5 `GET /api/admin/stats` *(Admin — wajib header `X-Admin-Password`)*
* **Response `200 OK`:**
  ```json
  {
    "total_tickets": 4,
    "high_priority_active": 1,
    "negative_count": 3,
    "positive_count": 1,
    "negative_percentage": 75.0,
    "by_priority": {"HIGH": 1, "MEDIUM": 2, "LOW": 1},
    "by_status": {"Open": 3, "In Progress": 0, "Resolved": 1}
  }
  ```

---

## 6. Cara Menjalankan Lokal (Mode Ringan untuk FE)
Ai dan Abdul **tidak perlu mengunduh model IndoBERT 500 MB** selama mengembangkan FE:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # Pastikan MODEL_BACKEND=mock
python run.py
```
Akses aplikasi di `http://127.0.0.1:5000` (password admin default: `admin123`).

---

## 7. *Acceptance Criteria* (Checklist Sebelum Pull Request)
- [ ] **Ai:** Form `/` menolak input kosong, sukses membuat tiket & menampilkan Nomor Tiket, dan klik link *"Cek Status Tiket"* langsung memuat status tiket tersebut di `/status`.
- [ ] **Ai:** Halaman `/status` menampilkan pesan rapi saat tiket tidak ditemukan (`404`) dan menampilkan balasan terbaru setelah diubah dari admin.
- [ ] **Abdul:** Login `/admin` menolak password salah (`401`), KPI & grafik Chart.js tampil dinamis mengikuti data SQLite, filter bekerja, dan modal berhasil mengubah status, prioritas, balasan CS, serta koreksi HITL.
- [ ] **Keamanan UI:** Semua teks ulasan/nama dari pengguna di-escape (`escapeHtml`) sebelum dirender ke tabel HTML agar bebas XSS.
- [ ] **Responsif:** Tampilan rapi di layar laptop (untuk demo *onsite*) maupun mobile.
