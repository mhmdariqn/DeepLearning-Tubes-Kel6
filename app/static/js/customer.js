(function () {
  "use strict";

  const DEFAULT_CS_REPLY =
    "Tiket Anda sedang dalam antrean peninjauan oleh tim Customer Service.";
  const NOT_FOUND_MESSAGE =
    "Nomor tiket tidak ditemukan. Periksa kembali kode tiket Anda.";

  function escapeHtml(value) {
    if (typeof window.escapeHtml === "function") {
      return window.escapeHtml(value);
    }
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function getStatusBadgeClass(status) {
    if (typeof window.getStatusBadgeClass === "function") {
      return window.getStatusBadgeClass(status);
    }
    switch (status) {
      case "In Progress":
        return "bg-blue-100 text-blue-700";
      case "Resolved":
        return "bg-emerald-100 text-emerald-700";
      case "Open":
      default:
        return "bg-slate-200 text-slate-700";
    }
  }

  function formatDateTime(isoString) {
    if (!isoString) {
      return "-";
    }
    const parsed = new Date(isoString);
    if (Number.isNaN(parsed.getTime())) {
      return String(isoString);
    }
    return new Intl.DateTimeFormat("id-ID", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      timeZoneName: "short",
    }).format(parsed);
  }

  async function copyToClipboard(text) {
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        return;
      } catch (_clipboardErr) {
        // Fallback ke execCommand bila izin clipboard API dibatasi browser
      }
    }
    const temp = document.createElement("textarea");
    temp.value = text;
    temp.setAttribute("readonly", "");
    temp.style.position = "fixed";
    temp.style.left = "-9999px";
    document.body.appendChild(temp);
    temp.select();
    const ok = document.execCommand("copy");
    document.body.removeChild(temp);
    if (!ok) {
      throw new Error("Salin otomatis tidak didukung browser ini.");
    }
  }

  function initMobileMenu() {
    const toggleBtn = document.getElementById("mobile-menu-btn");
    const mobileNav = document.getElementById("mobile-nav");
    if (!toggleBtn || !mobileNav) {
      return;
    }

    function setOpen(open) {
      mobileNav.classList.toggle("hidden", !open);
      toggleBtn.setAttribute("aria-expanded", String(open));
    }

    toggleBtn.addEventListener("click", function () {
      const isCurrentlyOpen = toggleBtn.getAttribute("aria-expanded") === "true";
      setOpen(!isCurrentlyOpen);
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && toggleBtn.getAttribute("aria-expanded") === "true") {
        setOpen(false);
        toggleBtn.focus();
      }
    });
  }

  function initReviewFormPage() {
    const form = document.getElementById("review-form");
    if (!form) {
      return;
    }

    const fields = {
      nama: document.getElementById("nama"),
      no_pesanan: document.getElementById("no_pesanan"),
      produk: document.getElementById("produk"),
      isi_ulasan: document.getElementById("isi_ulasan"),
    };
    const fieldLabels = {
      nama: "Nama Pelanggan",
      no_pesanan: "Nomor Pesanan",
      produk: "Nama Produk",
      isi_ulasan: "Isi Ulasan atau Keluhan",
    };

    const submitBtn = document.getElementById("submit-review-btn");
    const errorAlert = document.getElementById("form-error-alert");
    const errorText = document.getElementById("form-error-text");
    const successCard = document.getElementById("ticket-success-card");
    const successMsgText = document.getElementById("success-message-text");
    const createdTicketNoEl = document.getElementById("created-ticket-no");
    const checkStatusLink = document.getElementById("check-status-link");
    const copyBtn = document.getElementById("copy-ticket-btn");
    const copyFeedback = document.getElementById("copy-feedback-text");

    let latestTicketNo = "";

    function clearFieldErrors() {
      Object.values(fields).forEach(function (input) {
        if (!input) return;
        input.removeAttribute("aria-invalid");
        input.classList.remove("border-red-500");
        input.classList.add("border-slate-300");
      });
    }

    function markFieldInvalid(input) {
      if (!input) return;
      input.setAttribute("aria-invalid", "true");
      input.classList.remove("border-slate-300");
      input.classList.add("border-red-500");
    }

    function showError(message) {
      errorText.textContent = message;
      errorAlert.classList.remove("hidden");
    }

    function hideError() {
      errorAlert.classList.add("hidden");
      errorText.textContent = "";
    }

    Object.values(fields).forEach(function (input) {
      if (!input) return;
      input.addEventListener("input", function () {
        if (input.getAttribute("aria-invalid") === "true" && input.value.trim()) {
          input.removeAttribute("aria-invalid");
          input.classList.remove("border-red-500");
          input.classList.add("border-slate-300");
        }
      });
    });

    if (copyBtn) {
      copyBtn.addEventListener("click", async function () {
        if (!latestTicketNo) return;
        try {
          await copyToClipboard(latestTicketNo);
          copyBtn.textContent = "Nomor Tiket Tersalin";
          if (copyFeedback) {
            copyFeedback.textContent = "Kode " + latestTicketNo + " disalin ke clipboard.";
          }
          window.setTimeout(function () {
            copyBtn.textContent = "Salin Nomor Tiket";
          }, 2500);
        } catch (_err) {
          if (copyFeedback) {
            copyFeedback.textContent = "Gagal menyalin otomatis. Silakan blok dan salin kode tiket secara manual.";
          }
        }
      });
    }

    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      hideError();
      clearFieldErrors();

      const payload = {
        nama: fields.nama.value.trim(),
        no_pesanan: fields.no_pesanan.value.trim(),
        produk: fields.produk.value.trim(),
        isi_ulasan: fields.isi_ulasan.value.trim(),
      };

      const missingKeys = Object.keys(payload).filter(function (key) {
        return !payload[key];
      });

      if (missingKeys.length > 0) {
        missingKeys.forEach(function (key) {
          markFieldInvalid(fields[key]);
        });
        const missingNames = missingKeys.map(function (key) {
          return fieldLabels[key];
        });
        showError("Mohon lengkapi kolom wajib berikut: " + missingNames.join(", ") + ".");
        fields[missingKeys[0]].focus();
        return;
      }

      const defaultBtnText = "Kirim Ulasan & Buat Tiket";
      submitBtn.disabled = true;
      submitBtn.textContent = "Memproses...";

      try {
        const response = await fetch("/api/tickets", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });

        let data = {};
        try {
          data = await response.json();
        } catch (_parseErr) {
          data = {};
        }

        if (!response.ok) {
          showError(
            data.error || "Terjadi kendala saat membuat tiket. Periksa kembali isian Anda."
          );
          return;
        }

        latestTicketNo = String(data.ticket_no || "");
        createdTicketNoEl.textContent = latestTicketNo;
        if (data.message && successMsgText) {
          successMsgText.textContent =
            String(data.message) +
            " Simpan nomor tiket di bawah untuk memantau progres dan balasan CS.";
        }
        checkStatusLink.href = "/status?ticket=" + encodeURIComponent(latestTicketNo);
        if (copyFeedback) {
          copyFeedback.textContent = "";
        }
        if (copyBtn) {
          copyBtn.textContent = "Salin Nomor Tiket";
        }

        successCard.classList.remove("hidden");
        form.reset();
        clearFieldErrors();
        successCard.focus();
      } catch (_networkErr) {
        showError(
          "Tidak dapat terhubung ke server. Pastikan koneksi aktif lalu coba kirim kembali."
        );
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = defaultBtnText;
      }
    });
  }

  function initStatusPage() {
    const searchForm = document.getElementById("status-search-form");
    if (!searchForm) {
      return;
    }

    const ticketInput = document.getElementById("ticket-no-input");
    const searchBtn = document.getElementById("search-ticket-btn");
    const inputError = document.getElementById("search-input-error");

    const emptyState = document.getElementById("status-empty-state");
    const loadingState = document.getElementById("status-loading-state");
    const errorState = document.getElementById("status-error-state");
    const errorTitle = document.getElementById("status-error-title");
    const errorMessage = document.getElementById("status-error-message");
    const retryBtn = document.getElementById("retry-search-btn");
    const resultCard = document.getElementById("status-result-card");

    const resTicketNo = document.getElementById("res-ticket-no");
    const resStatusBadge = document.getElementById("res-status-badge");
    const resProduk = document.getElementById("res-produk");
    const resCreatedAt = document.getElementById("res-created-at");
    const resUpdatedAt = document.getElementById("res-updated-at");
    const resBalasanBox = document.getElementById("res-balasan-box");
    const copyResultBtn = document.getElementById("copy-result-ticket-btn");
    const refreshBtn = document.getElementById("refresh-status-btn");

    let activeTicketNo = "";

    function showOnlyState(target) {
      [emptyState, loadingState, errorState, resultCard].forEach(function (el) {
        if (!el) return;
        el.classList.toggle("hidden", el !== target);
      });
    }

    function setInputError(message) {
      if (!message) {
        inputError.classList.add("hidden");
        inputError.textContent = "";
        ticketInput.removeAttribute("aria-invalid");
        ticketInput.classList.remove("border-red-500");
        ticketInput.classList.add("border-slate-300");
        return;
      }
      inputError.textContent = message;
      inputError.classList.remove("hidden");
      ticketInput.setAttribute("aria-invalid", "true");
      ticketInput.classList.remove("border-slate-300");
      ticketInput.classList.add("border-red-500");
    }

    async function fetchTicketStatus(rawTicketNo, updateUrl) {
      const ticketNo = String(rawTicketNo || "").trim().toUpperCase();
      setInputError("");

      if (!ticketNo) {
        setInputError("Masukkan nomor tiket terlebih dahulu, contoh: TKT-2026-0001.");
        ticketInput.focus();
        return;
      }

      ticketInput.value = ticketNo;
      activeTicketNo = ticketNo;

      if (updateUrl) {
        const nextUrl = "/status?ticket=" + encodeURIComponent(ticketNo);
        window.history.replaceState(null, "", nextUrl);
      }

      searchBtn.disabled = true;
      searchBtn.textContent = "Mencari...";
      showOnlyState(loadingState);

      try {
        const response = await fetch("/api/tickets/" + encodeURIComponent(ticketNo), {
          method: "GET",
          headers: { Accept: "application/json" },
        });

        let data = {};
        try {
          data = await response.json();
        } catch (_parseErr) {
          data = {};
        }

        if (response.status === 404) {
          errorTitle.textContent = "Tiket Tidak Ditemukan";
          errorMessage.textContent = NOT_FOUND_MESSAGE;
          retryBtn.classList.add("hidden");
          showOnlyState(errorState);
          return;
        }

        if (!response.ok) {
          errorTitle.textContent = "Gagal Memuat Data Tiket";
          errorMessage.textContent =
            data.error || "Terjadi kendala pada server saat mengambil data tiket.";
          retryBtn.classList.remove("hidden");
          showOnlyState(errorState);
          return;
        }

        const safeTicketNo = String(data.ticket_no || ticketNo);
        const safeStatus = String(data.status || "Open");
        const safeProduk = String(data.produk || "-");
        const hasReply = Boolean(data.balasan_cs && String(data.balasan_cs).trim());

        resTicketNo.textContent = safeTicketNo;
        resStatusBadge.textContent = safeStatus;
        resStatusBadge.className =
          "inline-flex items-center rounded-md px-2.5 py-1 text-xs font-semibold " +
          getStatusBadgeClass(safeStatus);

        resProduk.textContent = safeProduk;
        resCreatedAt.textContent = formatDateTime(data.created_at);
        resUpdatedAt.textContent = formatDateTime(data.updated_at);

        if (hasReply) {
          resBalasanBox.classList.remove("text-slate-600", "italic");
          resBalasanBox.classList.add("text-slate-900", "bg-indigo-50", "border-indigo-200");
          resBalasanBox.classList.remove("bg-slate-50", "border-slate-200");
          resBalasanBox.innerHTML = escapeHtml(String(data.balasan_cs).trim()).replace(
            /\n/g,
            "<br>"
          );
        } else {
          resBalasanBox.classList.remove("text-slate-900", "bg-indigo-50", "border-indigo-200");
          resBalasanBox.classList.add("text-slate-600", "bg-slate-50", "border-slate-200");
          resBalasanBox.textContent = DEFAULT_CS_REPLY;
        }

        showOnlyState(resultCard);
      } catch (_networkErr) {
        errorTitle.textContent = "Koneksi Terputus";
        errorMessage.textContent =
          "Tidak dapat menghubungi server. Periksa koneksi Anda lalu coba cari lagi.";
        retryBtn.classList.remove("hidden");
        showOnlyState(errorState);
      } finally {
        searchBtn.disabled = false;
        searchBtn.textContent = "Cari Tiket";
      }
    }

    ticketInput.addEventListener("input", function () {
      if (ticketInput.getAttribute("aria-invalid") === "true" && ticketInput.value.trim()) {
        setInputError("");
      }
    });

    searchForm.addEventListener("submit", function (event) {
      event.preventDefault();
      fetchTicketStatus(ticketInput.value, true);
    });

    if (retryBtn) {
      retryBtn.addEventListener("click", function () {
        if (activeTicketNo) {
          fetchTicketStatus(activeTicketNo, false);
        }
      });
    }

    if (refreshBtn) {
      refreshBtn.addEventListener("click", function () {
        if (activeTicketNo) {
          fetchTicketStatus(activeTicketNo, false);
        }
      });
    }

    if (copyResultBtn) {
      copyResultBtn.addEventListener("click", async function () {
        if (!activeTicketNo) return;
        try {
          await copyToClipboard(activeTicketNo);
          copyResultBtn.textContent = "Tersalin";
          window.setTimeout(function () {
            copyResultBtn.textContent = "Salin Kode";
          }, 2000);
        } catch (_err) {
          copyResultBtn.textContent = "Gagal Salin";
        }
      });
    }

    const params = new URLSearchParams(window.location.search);
    const ticketFromUrl = params.get("ticket");
    if (ticketFromUrl && ticketFromUrl.trim()) {
      ticketInput.value = ticketFromUrl.trim();
      fetchTicketStatus(ticketFromUrl.trim(), false);
    } else {
      showOnlyState(emptyState);
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    initMobileMenu();
    initReviewFormPage();
    initStatusPage();
  });
})();
