/* RoadResQ Shared Frontend Helpers (U1) */
(function () {
  "use strict";

  const THEME_KEY = "rr-theme";

  function applyTheme(theme) {
    const html = document.documentElement;
    html.setAttribute("data-theme", theme);
    html.setAttribute("data-bs-theme", theme);
    const btn = document.getElementById("rrThemeToggle");
    if (btn) {
      const icon = btn.querySelector("i");
      const label = btn.querySelector(".rr-theme-label");
      if (theme === "dark") {
        if (icon) icon.className = "bi bi-sun-fill";
        if (label) label.textContent = "Light";
        btn.setAttribute("aria-label", "Switch to light mode");
      } else {
        if (icon) icon.className = "bi bi-moon-stars-fill";
        if (label) label.textContent = "Dark";
        btn.setAttribute("aria-label", "Switch to dark mode");
      }
    }
  }

  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY);
    const preferred =
      saved ||
      (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light");
    applyTheme(preferred);

    const btn = document.getElementById("rrThemeToggle");
    if (btn) {
      btn.addEventListener("click", function () {
        const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
        localStorage.setItem(THEME_KEY, next);
        applyTheme(next);
      });
    }
  }

  function showToast(message, variant) {
    const container = document.getElementById("rrToastContainer");
    if (!container || typeof bootstrap === "undefined") return;
    const tone = variant === "danger" || variant === "error" ? "danger" : variant === "warning" ? "warning" : "success";
    const el = document.createElement("div");
    el.className = `toast align-items-center text-bg-${tone} border-0`;
    el.setAttribute("role", "status");
    el.setAttribute("aria-live", "polite");
    el.innerHTML =
      '<div class="d-flex"><div class="toast-body"></div>' +
      '<button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button></div>';
    el.querySelector(".toast-body").textContent = message;
    container.appendChild(el);
    const toast = new bootstrap.Toast(el, { delay: 4000 });
    el.addEventListener("hidden.bs.toast", () => el.remove());
    toast.show();
  }

  function initConfirmForms() {
    const modalEl = document.getElementById("rrConfirmModal");
    if (!modalEl || typeof bootstrap === "undefined") return;
    const msgEl = modalEl.querySelector("#rrConfirmMessage");
    const confirmBtn = modalEl.querySelector("#rrConfirmProceed");
    const modal = new bootstrap.Modal(modalEl);
    let pendingForm = null;

    document.addEventListener("submit", function (e) {
      const form = e.target;
      if (!(form instanceof HTMLFormElement)) return;
      const msg = form.getAttribute("data-confirm");
      if (msg && !form.dataset.confirmed) {
        e.preventDefault();
        pendingForm = form;
        if (msgEl) msgEl.textContent = msg;
        modal.show();
      }
    });

    if (confirmBtn) {
      confirmBtn.addEventListener("click", function () {
        if (pendingForm) {
          pendingForm.dataset.confirmed = "1";
          modal.hide();
          pendingForm.submit();
        }
      });
    }
  }

  function initLoadingForms() {
    document.addEventListener("submit", function (e) {
      if (e.defaultPrevented) return;
      const form = e.target;
      if (!(form instanceof HTMLFormElement)) return;
      if (form.dataset.skipLoading === "true") return;
      if (form.getAttribute("data-confirm") && !form.dataset.confirmed) return;
      const submitBtn = form.querySelector('button[type="submit"][data-loading-text]');
      if (submitBtn) {
        if (!submitBtn.dataset.originalText) {
          submitBtn.dataset.originalText = submitBtn.textContent.trim();
        }
        submitBtn.disabled = true;
        submitBtn.textContent = submitBtn.getAttribute("data-loading-text") || "Please wait...";
      }
    });

    window.addEventListener("pageshow", function () {
      document.querySelectorAll('button[type="submit"][data-loading-text]').forEach(function (btn) {
        if (btn.dataset.originalText) {
          btn.disabled = false;
          btn.textContent = btn.dataset.originalText;
        }
      });
    });
  }

  window.RoadResQ = {
    applyTheme,
    showToast,
  };

  document.addEventListener("DOMContentLoaded", function () {
    initTheme();
    initConfirmForms();
    initLoadingForms();
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(function () {});
    }
  });
})();
