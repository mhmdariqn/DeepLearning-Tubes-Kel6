"""Aturan penentuan prioritas tiket otomatis (Tabel 3.2).

TODO (Ariq):
- Evaluasi dari atas ke bawah:
  1. Indikasi risiko tinggi (pembayaran/refund, penipuan/akun, barang rusak/hilang) -> HIGH
  2. Sentimen Negative atau confidence < threshold -> MEDIUM
  3. Sentimen Positive dan confidence >= threshold -> LOW
"""
