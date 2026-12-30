"""Penyimpanan tiket pada basis data SQLite (skema Bab III.4 Proposal Kelompok 6)."""
from contextlib import contextmanager
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


@contextmanager
def get_connection(db_path: str) -> Iterator[sqlite3.Connection]:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db(db_path: str) -> None:
    """Membuat tabel tickets jika belum tersedia."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_no TEXT UNIQUE NOT NULL,
                nama TEXT NOT NULL,
                no_pesanan TEXT NOT NULL,
                produk TEXT NOT NULL,
                isi_ulasan TEXT NOT NULL,
                sentimen_prediksi TEXT NOT NULL,
                confidence REAL NOT NULL,
                prioritas TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Open',
                balasan_cs TEXT,
                sentimen_koreksi TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def _generate_ticket_no(conn: sqlite3.Connection) -> str:
    year = datetime.now().year
    row = conn.execute("SELECT COUNT(*) AS cnt FROM tickets").fetchone()
    seq = int(row["cnt"]) + 1
    while True:
        candidate = f"TKT-{year}-{seq:04d}"
        exists = conn.execute(
            "SELECT 1 FROM tickets WHERE ticket_no = ?", (candidate,)
        ).fetchone()
        if not exists:
            return candidate
        seq += 1


def create_ticket(
    db_path: str,
    *,
    nama: str,
    no_pesanan: str,
    produk: str,
    isi_ulasan: str,
    sentimen_prediksi: str,
    confidence: float,
    prioritas: str,
) -> dict:
    """Menyimpan tiket baru dengan status awal Open dan mengembalikan barisnya."""
    now = _now_iso()
    with get_connection(db_path) as conn:
        ticket_no = _generate_ticket_no(conn)
        conn.execute(
            """
            INSERT INTO tickets (
                ticket_no, nama, no_pesanan, produk, isi_ulasan,
                sentimen_prediksi, confidence, prioritas, status,
                balasan_cs, sentimen_koreksi, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Open', NULL, NULL, ?, ?)
            """,
            (
                ticket_no,
                nama,
                no_pesanan,
                produk,
                isi_ulasan,
                sentimen_prediksi,
                round(float(confidence), 4),
                prioritas,
                now,
                now,
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM tickets WHERE ticket_no = ?", (ticket_no,)
        ).fetchone()
        return dict(row)


def get_ticket_by_no(db_path: str, ticket_no: str) -> dict | None:
    """Mengambil satu tiket berdasarkan ticket_no."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM tickets WHERE ticket_no = ?", (ticket_no,)
        ).fetchone()
        return dict(row) if row else None


def list_tickets(
    db_path: str,
    *,
    status: str | None = None,
    sentiment: str | None = None,
    priority: str | None = None,
) -> list[dict]:
    """Mengambil daftar tiket terurut HIGH -> MEDIUM -> LOW, lalu terbaru."""
    clauses: list[str] = []
    params: list[str] = []

    if status:
        clauses.append("status = ?")
        params.append(status)
    if sentiment:
        clauses.append("COALESCE(sentimen_koreksi, sentimen_prediksi) = ?")
        params.append(sentiment)
    if priority:
        clauses.append("prioritas = ?")
        params.append(priority)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT * FROM tickets
        {where_sql}
        ORDER BY
            CASE prioritas WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END ASC,
            created_at DESC
    """
    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def update_ticket_admin(
    db_path: str,
    ticket_no: str,
    *,
    status: str | None = None,
    prioritas: str | None = None,
    balasan_cs: str | None = None,
    sentimen_koreksi: str | None = None,
) -> dict | None:
    """Memperbarui tiket oleh Admin CS tanpa pernah mengubah sentimen_prediksi."""
    updates: list[str] = []
    params: list[str | None] = []

    if status is not None:
        updates.append("status = ?")
        params.append(status)
    if prioritas is not None:
        updates.append("prioritas = ?")
        params.append(prioritas)
    if balasan_cs is not None:
        updates.append("balasan_cs = ?")
        params.append(balasan_cs)
    if sentimen_koreksi is not None:
        updates.append("sentimen_koreksi = ?")
        params.append(sentimen_koreksi)

    if not updates:
        return get_ticket_by_no(db_path, ticket_no)

    updates.append("updated_at = ?")
    params.append(_now_iso())
    params.append(ticket_no)

    with get_connection(db_path) as conn:
        cur = conn.execute(
            f"UPDATE tickets SET {', '.join(updates)} WHERE ticket_no = ?",
            params,
        )
        conn.commit()
        if cur.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT * FROM tickets WHERE ticket_no = ?", (ticket_no,)
        ).fetchone()
        return dict(row)


def get_stats(db_path: str) -> dict:
    """Menghitung ringkasan KPI dan distribusi sentimen/prioritas/status untuk dasbor admin."""
    with get_connection(db_path) as conn:
        total = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        high_active = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE prioritas = 'HIGH' AND status != 'Resolved'"
        ).fetchone()[0]
        neg_count = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE COALESCE(sentimen_koreksi, sentimen_prediksi) = 'Negative'"
        ).fetchone()[0]
        pos_count = conn.execute(
            "SELECT COUNT(*) FROM tickets WHERE COALESCE(sentimen_koreksi, sentimen_prediksi) = 'Positive'"
        ).fetchone()[0]
        by_priority = {
            r["prioritas"]: r["cnt"]
            for r in conn.execute(
                "SELECT prioritas, COUNT(*) AS cnt FROM tickets GROUP BY prioritas"
            ).fetchall()
        }
        by_status = {
            r["status"]: r["cnt"]
            for r in conn.execute(
                "SELECT status, COUNT(*) AS cnt FROM tickets GROUP BY status"
            ).fetchall()
        }

    neg_pct = round((neg_count / total) * 100, 1) if total > 0 else 0.0
    return {
        "total_tickets": total,
        "high_priority_active": high_active,
        "negative_count": neg_count,
        "positive_count": pos_count,
        "negative_percentage": neg_pct,
        "by_priority": {
            "HIGH": by_priority.get("HIGH", 0),
            "MEDIUM": by_priority.get("MEDIUM", 0),
            "LOW": by_priority.get("LOW", 0),
        },
        "by_status": {
            "Open": by_status.get("Open", 0),
            "In Progress": by_status.get("In Progress", 0),
            "Resolved": by_status.get("Resolved", 0),
        },
    }
