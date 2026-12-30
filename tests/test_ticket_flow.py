"""Integration tests alur end-to-end: buat tiket -> admin tinjau & balas -> pelanggan cek status."""
from app import create_app


def _make_client(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(tmp_path / "test_tickets.db"),
            "ADMIN_PASSWORD": "secret-test-pw",
            "MODEL_BACKEND": "mock",
            "CONFIDENCE_THRESHOLD": 0.75,
        }
    )
    return app.test_client()


def test_full_ticket_flow_and_hitl(tmp_path):
    client = _make_client(tmp_path)

    # 1. Pelanggan kirim komplain pembayaran sopan
    create_res = client.post(
        "/api/tickets",
        json={
            "nama": "Siti",
            "no_pesanan": "INV-101",
            "produk": "Earbuds Pro",
            "isi_ulasan": "Mohon bantu, saldo terpotong dua kali saat pembayaran.",
        },
    )
    assert create_res.status_code == 201
    ticket_no = create_res.get_json()["ticket_no"]
    assert ticket_no.startswith("TKT-")

    # 2. Admin endpoint ditolak tanpa password
    assert client.get("/api/admin/tickets").status_code == 401
    assert client.get("/api/admin/stats").status_code == 401

    # 3. Admin melihat tiket masuk dengan prioritas HIGH
    headers = {"X-Admin-Password": "secret-test-pw"}
    list_res = client.get("/api/admin/tickets", headers=headers)
    assert list_res.status_code == 200
    tickets = list_res.get_json()["tickets"]
    assert len(tickets) == 1
    assert tickets[0]["prioritas"] == "HIGH"
    original_pred = tickets[0]["sentimen_prediksi"]

    # 4. Admin memperbarui status, mengirim balasan resmi, dan melakukan koreksi HITL
    patch_res = client.patch(
        f"/api/admin/tickets/{ticket_no}",
        headers=headers,
        json={
            "status": "Resolved",
            "prioritas": "HIGH",
            "balasan_cs": "Dana kelebihan sudah kami refund ke saldo Anda.",
            "sentimen_koreksi": "Negative",
        },
    )
    assert patch_res.status_code == 200
    updated = patch_res.get_json()["ticket"]
    assert updated["sentimen_prediksi"] == original_pred  # jejak prediksi awal tetap terjaga
    assert updated["sentimen_koreksi"] == "Negative"

    # 5. Admin cek stats KPI
    stats_res = client.get("/api/admin/stats", headers=headers)
    assert stats_res.status_code == 200
    stats = stats_res.get_json()
    assert stats["total_tickets"] == 1
    assert stats["high_priority_active"] == 0
    assert stats["negative_count"] == 1

    # 6. Pelanggan cek status tiket dan melihat balasan resmi (tanpa data internal)
    pub_res = client.get(f"/api/tickets/{ticket_no}")
    assert pub_res.status_code == 200
    pub_data = pub_res.get_json()
    assert pub_data["status"] == "Resolved"
    assert "refund" in pub_data["balasan_cs"]
    assert "sentimen_prediksi" not in pub_data
    assert "sentimen_koreksi" not in pub_data


def test_validation_error_on_empty_fields(tmp_path):
    client = _make_client(tmp_path)
    res = client.post("/api/tickets", json={"nama": "Budi"})
    assert res.status_code == 400
