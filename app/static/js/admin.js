/* Dashboard Admin CS: login, KPI, grafik sentimen, antrean tiket, dan modal Kelola (PRD 4.3). */
(function () {
  "use strict";

  const PASSWORD_KEY = "adminPassword";
  const BADGE = "inline-flex items-center rounded-md px-2.5 py-1 text-xs font-semibold ";

  const esc = window.escapeHtml;
  const $ = function (id) {
    return document.getElementById(id);
  };

  let password = "";
  let tickets = [];
  let activeTicket = null;
  let chart = null;
  let listRequestId = 0;

  class UnauthorizedError extends Error {}

  function show(el, visible) {
    el.classList.toggle("hidden", !visible);
  }

  function showMessage(el, message) {
    el.textContent = message || "";
    show(el, Boolean(message));
  }

  async function api(url, options) {
    const opts = options || {};
    let response;
    try {
      response = await fetch(url, {
        method: opts.method || "GET",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
          "X-Admin-Password": password,
        },
        body: opts.body ? JSON.stringify(opts.body) : undefined,
        cache: "no-store",
      });
    } catch (_networkErr) {
      throw new Error("Tidak dapat terhubung ke server. Periksa koneksi lalu coba lagi.");
    }

    if (response.status === 401) {
      throw new UnauthorizedError("Kata sandi admin salah.");
    }

    const data = await response.json().catch(function () {
      return {};
    });
    if (!response.ok) {
      throw new Error(data.error || "Terjadi kendala pada server.");
    }
    return data;
  }

  function setAuthenticated(authenticated) {
    show($("login-view"), !authenticated);
    show($("dashboard-view"), authenticated);
    document.querySelectorAll("[data-logout]").forEach(function (button) {
      button.classList.toggle("hidden", !authenticated);
      button.classList.toggle("inline-flex", authenticated);
    });
  }

  function logout(message) {
    password = "";
    tickets = [];
    activeTicket = null;
    listRequestId += 1;
    sessionStorage.removeItem(PASSWORD_KEY);
    if ($("ticket-dialog").open) {
      $("ticket-dialog").close();
    }
    $("ticket-rows").innerHTML = "";
    $("login-form").reset();
    showMessage($("login-error"), message);
    showMessage($("dashboard-success"), "");
    setAuthenticated(false);
    $("admin-password").focus();
  }

  function handleError(error, target) {
    if (error instanceof UnauthorizedError) {
      logout(error.message);
      return;
    }
    showMessage(target, error.message);
  }

  /* ---------- KPI dan grafik ---------- */

  function renderStats(stats) {
    $("kpi-total").textContent = stats.total_tickets;
    $("kpi-high").textContent = stats.high_priority_active;
    $("kpi-negative").textContent = stats.negative_percentage + "%";
    renderChart(stats.negative_count, stats.positive_count);
  }

  function renderChart(negative, positive) {
    const empty = negative + positive === 0;
    const unavailable = !window.Chart;
    show($("chart-wrap"), !empty && !unavailable);
    showMessage(
      $("chart-empty"),
      empty
        ? "Belum ada data tiket."
        : unavailable
          ? "Grafik tidak dapat dimuat. Negatif: " + negative + ", Positif: " + positive + "."
          : ""
    );
    if (empty || unavailable) {
      return;
    }

    if (chart) {
      chart.data.datasets[0].data = [negative, positive];
      chart.update();
      return;
    }
    chart = new window.Chart($("sentiment-chart"), {
      type: "doughnut",
      data: {
        labels: ["Negative", "Positive"],
        datasets: [{ data: [negative, positive], backgroundColor: ["#dc2626", "#059669"] }],
      },
      options: {
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
      },
    });
  }

  async function loadStats() {
    renderStats(await api("/api/admin/stats"));
  }

  /* ---------- Tabel antrean ---------- */

  function effectiveSentiment(ticket) {
    return ticket.sentimen_koreksi || ticket.sentimen_prediksi;
  }

  function isCorrected(ticket) {
    return Boolean(ticket.sentimen_koreksi) && ticket.sentimen_koreksi !== ticket.sentimen_prediksi;
  }

  function percent(confidence) {
    return Math.round(Number(confidence) * 100) + "%";
  }

  function badge(text, colorClass) {
    return '<span class="' + BADGE + colorClass + '">' + esc(text) + "</span>";
  }

  function predictionCell(ticket) {
    const sentiment = effectiveSentiment(ticket);
    const detail = isCorrected(ticket)
      ? "Dikoreksi CS (AI: " + ticket.sentimen_prediksi + " " + percent(ticket.confidence) + ")"
      : "Keyakinan " + percent(ticket.confidence);
    return (
      badge(sentiment, window.getSentimentBadgeClass(sentiment)) +
      '<div class="mt-1 text-xs text-slate-600">' + esc(detail) + "</div>"
    );
  }

  function ticketRow(ticket) {
    return (
      '<tr class="align-top hover:bg-slate-50">' +
      '<td data-label="No. Tiket" class="px-3 py-3 font-mono text-xs font-bold text-slate-900 md:whitespace-nowrap">' +
      esc(ticket.ticket_no) +
      "</td>" +
      '<td data-label="Pelanggan &amp; Produk" class="px-3 py-3 break-words">' +
      '<div class="font-semibold text-slate-900">' + esc(ticket.nama) + "</div>" +
      '<div class="text-xs text-slate-600">' + esc(ticket.produk) + "</div></td>" +
      '<td data-label="Isi Ulasan" class="px-3 py-3 md:max-w-[14rem]">' +
      '<div class="line-clamp-2 break-words" title="' + esc(ticket.isi_ulasan) + '">' +
      esc(ticket.isi_ulasan) +
      "</div></td>" +
      '<td data-label="Prediksi AI" class="px-3 py-3">' + predictionCell(ticket) + "</td>" +
      '<td data-label="Prioritas" class="px-3 py-3">' +
      badge(ticket.prioritas, window.getPriorityBadgeClass(ticket.prioritas)) +
      "</td>" +
      '<td data-label="Status" class="px-3 py-3 whitespace-nowrap">' +
      badge(ticket.status, window.getStatusBadgeClass(ticket.status)) +
      "</td>" +
      '<td class="px-3 py-3 text-right">' +
      '<button type="button" data-manage="' + esc(ticket.ticket_no) + '" ' +
      'class="inline-flex items-center justify-center min-h-[44px] px-4 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-sm font-semibold text-white transition-colors">' +
      "Kelola</button></td></tr>"
    );
  }

  function showTableMessage(message) {
    showMessage($("table-message"), message);
    show($("table-wrap"), !message);
  }

  async function loadTickets() {
    const requestId = ++listRequestId;
    const params = new URLSearchParams();
    [
      ["priority", "filter-priority"],
      ["status", "filter-status"],
      ["sentiment", "filter-sentiment"],
    ].forEach(function (pair) {
      if ($(pair[1]).value) {
        params.set(pair[0], $(pair[1]).value);
      }
    });

    const query = params.toString();
    const data = await api("/api/admin/tickets" + (query ? "?" + query : ""));
    // Abaikan respons lama bila filter sudah diubah lagi.
    if (requestId !== listRequestId) {
      return;
    }
    tickets = data.tickets;
    $("ticket-rows").innerHTML = tickets.map(ticketRow).join("");
    showTableMessage(
      tickets.length
        ? ""
        : query
          ? "Tidak ada tiket yang cocok dengan filter."
          : "Belum ada tiket masuk."
    );
  }

  async function refresh() {
    showMessage($("dashboard-error"), "");
    try {
      await Promise.all([loadStats(), loadTickets()]);
    } catch (error) {
      // Jangan tampilkan data lama yang tidak sesuai filter saat pemuatan gagal.
      if (!(error instanceof UnauthorizedError)) {
        showTableMessage("Data tiket gagal dimuat.");
      }
      handleError(error, $("dashboard-error"));
    }
  }

  /* ---------- Modal Kelola ---------- */

  function openDialog(ticket) {
    activeTicket = ticket;
    $("dialog-title").textContent = ticket.ticket_no;
    $("dialog-meta").textContent =
      ticket.nama + " · Pesanan " + ticket.no_pesanan + " · " + ticket.produk;
    $("dialog-review").textContent = ticket.isi_ulasan;
    $("dialog-prediction").textContent =
      ticket.sentimen_prediksi + " (" + percent(ticket.confidence) + ")";
    $("edit-priority").value = ticket.prioritas;
    $("edit-status").value = ticket.status;
    $("edit-sentiment").value = isCorrected(ticket) ? ticket.sentimen_koreksi : "";
    $("edit-reply").value = ticket.balasan_cs || "";
    showMessage($("dialog-error"), "");
    showMessage($("dashboard-success"), "");
    $("ticket-dialog").showModal();
  }

  async function saveTicket(event) {
    event.preventDefault();
    if (!activeTicket) {
      return;
    }
    const ticketNo = activeTicket.ticket_no;

    let correction = $("edit-sentiment").value;
    // Backend mengabaikan "" sehingga koreksi lama tidak terhapus. Untuk kembali ke
    // "Sesuai AI", kirim nilai prediksi AI agar sentimen efektifnya sama lagi.
    if (!correction && activeTicket.sentimen_koreksi) {
      correction = activeTicket.sentimen_prediksi;
    }

    const button = $("save-btn");
    button.disabled = true;
    button.textContent = "Menyimpan...";
    showMessage($("dialog-error"), "");

    try {
      await api("/api/admin/tickets/" + encodeURIComponent(ticketNo), {
        method: "PATCH",
        body: {
          prioritas: $("edit-priority").value,
          status: $("edit-status").value,
          sentimen_koreksi: correction,
          balasan_cs: $("edit-reply").value.trim(),
        },
      });
      $("ticket-dialog").close();
      showMessage($("dashboard-success"), "Perubahan tiket " + ticketNo + " tersimpan.");
      await refresh();
    } catch (error) {
      handleError(error, $("dialog-error"));
    } finally {
      button.disabled = false;
      button.textContent = "Simpan Perubahan";
    }
  }

  /* ---------- Login ---------- */

  async function login(candidate) {
    const button = $("login-btn");
    button.disabled = true;
    button.textContent = "Memeriksa...";
    showMessage($("login-error"), "");
    password = candidate;

    try {
      // Header HTTP hanya menerima karakter Latin-1.
      if (/[^\u0000-\u00ff]/.test(candidate)) {
        throw new UnauthorizedError("Kata sandi admin salah.");
      }
      const stats = await api("/api/admin/stats");
      sessionStorage.setItem(PASSWORD_KEY, candidate);
      $("login-form").reset();
      setAuthenticated(true);
      renderStats(stats);
      showTableMessage("Memuat tiket...");
      await refresh();
    } catch (error) {
      handleError(error, $("login-error"));
    } finally {
      button.disabled = false;
      button.textContent = "Masuk";
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    $("login-form").addEventListener("submit", function (event) {
      event.preventDefault();
      const value = $("admin-password").value;
      if (!value) {
        showMessage($("login-error"), "Masukkan kata sandi admin.");
        return;
      }
      login(value);
    });

    document.querySelectorAll("[data-logout]").forEach(function (button) {
      button.addEventListener("click", function () {
        logout("");
      });
    });

    ["filter-priority", "filter-status", "filter-sentiment"].forEach(function (id) {
      $(id).addEventListener("change", refresh);
    });
    $("reload-btn").addEventListener("click", refresh);

    $("ticket-rows").addEventListener("click", function (event) {
      const button = event.target.closest("[data-manage]");
      if (!button) {
        return;
      }
      const ticket = tickets.find(function (item) {
        return item.ticket_no === button.dataset.manage;
      });
      if (ticket) {
        openDialog(ticket);
      }
    });

    document.querySelectorAll("[data-close]").forEach(function (button) {
      button.addEventListener("click", function () {
        $("ticket-dialog").close();
      });
    });
    $("ticket-form").addEventListener("submit", saveTicket);

    const saved = sessionStorage.getItem(PASSWORD_KEY);
    if (saved) {
      login(saved);
    }
  });
})();
