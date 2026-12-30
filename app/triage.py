"""Aturan penentuan prioritas tiket otomatis (Tabel 3.2 Proposal Kelompok 6)."""

HIGH_RISK_PHRASES: dict[str, tuple[str, ...]] = {
    "pembayaran_refund": (
        "saldo terpotong dua kali",
        "terpotong dua kali",
        "double charge",
        "pembayaran ganda",
        "refund belum masuk",
        "dana belum kembali",
        "uang belum kembali",
        "gagal refund",
    ),
    "penipuan_akun": (
        "transaksi tidak dikenal",
        "akun dibobol",
        "akun diblokir",
        "penipuan",
        "scam",
        "tidak bisa login",
        "akses akun",
    ),
    "barang_rusak_hilang": (
        "barang tidak diterima",
        "paket hilang",
        "barang hilang",
        "barang rusak parah",
        "pecah saat diterima",
        "tidak sampai",
        "kosong saat dibuka",
    ),
}


def detect_high_risk(text: str) -> str | None:
    """Mengembalikan kategori risiko tinggi pertama yang cocok, atau None."""
    lower = text.lower()
    for category, phrases in HIGH_RISK_PHRASES.items():
        for phrase in phrases:
            if phrase in lower:
                return category
    return None


def determine_priority(
    text: str,
    sentiment: str,
    confidence: float,
    threshold: float = 0.75,
) -> dict:
    """Evaluasi Tabel 3.2 dari atas ke bawah dan pakai aturan pertama yang terpenuhi."""
    risk_category = detect_high_risk(text)
    if risk_category is not None:
        return {
            "prioritas": "HIGH",
            "alasan": f"Indikasi risiko tinggi ({risk_category})",
        }

    if sentiment == "Negative" or confidence < threshold:
        return {
            "prioritas": "MEDIUM",
            "alasan": "Sentimen negatif atau confidence di bawah ambang peninjauan",
        }

    return {
        "prioritas": "LOW",
        "alasan": "Sentimen positif dengan confidence memenuhi ambang",
    }
