"""Halaman web dan endpoint REST API (Tabel 3.3).

TODO (Ariq):
- Halaman web: /, /status, /admin
- Endpoint publik:
  - POST /api/tickets
  - GET  /api/tickets/<ticket_no>
- Endpoint admin (dilindungi autentikasi env var):
  - GET   /api/admin/tickets
  - PATCH /api/admin/tickets/<ticket_no>
  - GET   /api/admin/stats
"""
