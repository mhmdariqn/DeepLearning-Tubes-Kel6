"""Unit tests untuk aturan prioritas Tabel 3.2 (indikasi risiko, ambang confidence, dan prioritas)."""
from app.triage import determine_priority


def test_polite_double_charge_is_high_priority():
    res = determine_priority(
        text="Mohon bantu, saldo terpotong dua kali saat checkout.",
        sentiment="Positive",
        confidence=0.92,
        threshold=0.75,
    )
    assert res["prioritas"] == "HIGH"


def test_unknown_transaction_is_high_priority():
    res = determine_priority(
        text="Ada transaksi tidak dikenal pada akun saya, mohon dicek.",
        sentiment="Negative",
        confidence=0.88,
        threshold=0.75,
    )
    assert res["prioritas"] == "HIGH"


def test_mild_negative_review_is_medium_priority():
    res = determine_priority(
        text="Warna barang kurang bagus dan sedikit berbeda dari foto.",
        sentiment="Negative",
        confidence=0.95,
        threshold=0.75,
    )
    assert res["prioritas"] == "MEDIUM"


def test_low_confidence_positive_triggers_medium_review():
    res = determine_priority(
        text="Barang lumayan tapi pengiriman agak lama.",
        sentiment="Positive",
        confidence=0.60,
        threshold=0.75,
    )
    assert res["prioritas"] == "MEDIUM"


def test_high_confidence_positive_is_low_appreciation():
    res = determine_priority(
        text="Barang sangat bagus, pengiriman cepat, puas sekali!",
        sentiment="Positive",
        confidence=0.93,
        threshold=0.75,
    )
    assert res["prioritas"] == "LOW"
