"""Halaman web dan endpoint REST API sesuai Tabel 3.3 Proposal Kelompok 6."""
from functools import wraps
from flask import Blueprint, current_app, jsonify, render_template, request

from . import database as db
from .triage import determine_priority

bp = Blueprint("main", __name__)

VALID_STATUSES = {"Open", "In Progress", "Resolved"}
VALID_PRIORITIES = {"HIGH", "MEDIUM", "LOW"}
VALID_SENTIMENTS = {"Positive", "Negative"}


def require_admin(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        provided = request.headers.get("X-Admin-Password", "")
        expected = current_app.config["ADMIN_PASSWORD"]
        if not provided or provided != expected:
            return jsonify({"error": "Autentikasi admin diperlukan."}), 401
        return fn(*args, **kwargs)
    return wrapper


# ==================== HALAMAN WEB ====================

@bp.route("/")
def page_index():
    return render_template("index.html")


@bp.route("/status")
def page_status():
    return render_template("status.html")


@bp.route("/admin")
def page_admin():
    return render_template("admin.html")


# ==================== REST API (TABEL 3.3) ====================

@bp.route("/api/tickets", methods=["POST"])
def api_create_ticket():
    payload = request.get_json(silent=True) or {}
    nama = str(payload.get("nama", "")).strip()
    no_pesanan = str(payload.get("no_pesanan", "")).strip()
    produk = str(payload.get("produk", "")).strip()
    isi_ulasan = str(payload.get("isi_ulasan", "")).strip()

    if not all([nama, no_pesanan, produk, isi_ulasan]):
        return jsonify({"error": "Semua kolom (nama, no_pesanan, produk, isi_ulasan) wajib diisi."}), 400

    sentiment_service = current_app.extensions["sentiment_service"]
    pred = sentiment_service.predict(isi_ulasan)
    triage = determine_priority(
        text=isi_ulasan,
        sentiment=pred["sentiment"],
        confidence=pred["confidence"],
        threshold=current_app.config["CONFIDENCE_THRESHOLD"],
    )

    ticket = db.create_ticket(
        current_app.config["DATABASE_PATH"],
        nama=nama,
        no_pesanan=no_pesanan,
        produk=produk,
        isi_ulasan=isi_ulasan,
        sentimen_prediksi=pred["sentiment"],
        confidence=pred["confidence"],
        prioritas=triage["prioritas"],
    )

    return jsonify(
        {
            "ticket_no": ticket["ticket_no"],
            "status": ticket["status"],
            "message": "Ulasan berhasil diterima dan tiket telah dibuat.",
        }
    ), 201


@bp.route("/api/tickets/<ticket_no>", methods=["GET"])
def api_get_ticket_public(ticket_no: str):
    ticket = db.get_ticket_by_no(current_app.config["DATABASE_PATH"], ticket_no.strip())
    if not ticket:
        return jsonify({"error": "Nomor tiket tidak ditemukan."}), 404

    # Hanya kembalikan informasi publik agar data internal tidak terekspos
    return jsonify(
        {
            "ticket_no": ticket["ticket_no"],
            "produk": ticket["produk"],
            "status": ticket["status"],
            "balasan_cs": ticket["balasan_cs"],
            "created_at": ticket["created_at"],
            "updated_at": ticket["updated_at"],
        }
    )


@bp.route("/api/admin/tickets", methods=["GET"])
@require_admin
def api_admin_list_tickets():
    status = request.args.get("status") or None
    sentiment = request.args.get("sentiment") or None
    priority = request.args.get("priority") or None

    tickets = db.list_tickets(
        current_app.config["DATABASE_PATH"],
        status=status,
        sentiment=sentiment,
        priority=priority,
    )
    return jsonify({"tickets": tickets})


@bp.route("/api/admin/tickets/<ticket_no>", methods=["PATCH"])
@require_admin
def api_admin_update_ticket(ticket_no: str):
    payload = request.get_json(silent=True) or {}
    status = payload.get("status")
    prioritas = payload.get("prioritas")
    balasan_cs = payload.get("balasan_cs")
    sentimen_koreksi = payload.get("sentimen_koreksi")

    if status is not None and status not in VALID_STATUSES:
        return jsonify({"error": f"Status tidak valid. Pilih: {sorted(VALID_STATUSES)}"}), 400
    if prioritas is not None and prioritas not in VALID_PRIORITIES:
        return jsonify({"error": f"Prioritas tidak valid. Pilih: {sorted(VALID_PRIORITIES)}"}), 400
    if sentimen_koreksi is not None and sentimen_koreksi != "" and sentimen_koreksi not in VALID_SENTIMENTS:
        return jsonify({"error": f"Sentimen koreksi tidak valid. Pilih: {sorted(VALID_SENTIMENTS)}"}), 400
    if sentimen_koreksi == "":
        sentimen_koreksi = None

    updated = db.update_ticket_admin(
        current_app.config["DATABASE_PATH"],
        ticket_no.strip(),
        status=status,
        prioritas=prioritas,
        balasan_cs=balasan_cs,
        sentimen_koreksi=sentimen_koreksi,
    )
    if not updated:
        return jsonify({"error": "Nomor tiket tidak ditemukan."}), 404
    return jsonify({"ticket": updated})


@bp.route("/api/admin/stats", methods=["GET"])
@require_admin
def api_admin_stats():
    stats = db.get_stats(current_app.config["DATABASE_PATH"])
    return jsonify(stats)
