/* Helper bersama semua halaman: escapeHtml dan warna badge (PRD bagian 3).
   customer.js memakai window.escapeHtml dan window.getStatusBadgeClass bila tersedia. */
(function () {
  "use strict";

  const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

  const STATUS_BADGES = {
    Open: "bg-slate-200 text-slate-700",
    "In Progress": "bg-blue-100 text-blue-700",
    Resolved: "bg-emerald-100 text-emerald-700",
  };

  const PRIORITY_BADGES = {
    HIGH: "bg-red-100 text-red-700",
    MEDIUM: "bg-amber-100 text-amber-800",
    LOW: "bg-emerald-100 text-emerald-700",
  };

  const SENTIMENT_BADGES = {
    Negative: "bg-red-100 text-red-700",
    Positive: "bg-emerald-100 text-emerald-700",
  };

  const FALLBACK = "bg-slate-200 text-slate-700";

  window.escapeHtml = function (value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
      return ESCAPES[ch];
    });
  };

  window.getStatusBadgeClass = function (status) {
    return STATUS_BADGES[status] || FALLBACK;
  };

  window.getPriorityBadgeClass = function (priority) {
    return PRIORITY_BADGES[priority] || FALLBACK;
  };

  window.getSentimentBadgeClass = function (sentiment) {
    return SENTIMENT_BADGES[sentiment] || FALLBACK;
  };
})();
