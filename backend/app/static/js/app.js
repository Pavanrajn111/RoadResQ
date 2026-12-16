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

  function initSelectableCards() {
    function syncGroup(input) {
      const name = input.getAttribute("name");
      const scope = name
        ? document.querySelectorAll(`.rr-selectable-card input[name="${CSS.escape(name)}"]`)
        : [input];
      scope.forEach(function (radio) {
        const card = radio.closest(".rr-selectable-card");
        if (!card) return;
        card.classList.toggle("is-selected", radio.checked);
        const icon = card.querySelector(".rr-pick-check i");
        if (icon) {
          icon.className = radio.checked ? "bi bi-check-circle-fill" : "bi bi-circle";
        }
      });
    }

    document.querySelectorAll(".rr-selectable-card input[type='radio']").forEach(function (radio) {
      syncGroup(radio);
      radio.addEventListener("change", function () {
        syncGroup(radio);
      });
    });
  }

  function initLandingPage() {
    const heroCard = document.getElementById("heroSelectorCard");
    if (!heroCard) return;

    const previewBox = document.getElementById("heroServicePreview");
    const previewTitle = document.getElementById("previewTitle");
    const previewBadge = document.getElementById("previewQuoteBadge");
    const previewVehicle = document.getElementById("previewVehicleLabel");
    const previewPrice = document.getElementById("previewPriceLabel");
    const previewDesc = document.getElementById("previewDescLabel");
    const proceedBtn = document.getElementById("heroProceedBtn");
    const proceedText = document.getElementById("heroProceedText");

    const detailCard = document.getElementById("pricingDetailCard");
    const detailTitle = document.getElementById("detailTitle");
    const detailQuoteNote = document.getElementById("detailQuoteNote");
    const detailDesc = document.getElementById("detailDesc");
    const detailPrice = document.getElementById("detailPrice");
    const detailIcon = document.getElementById("detailIcon");
    const detailRequestBtn = document.getElementById("detailRequestBtn");

    function updatePickCards(selector) {
      document.querySelectorAll(selector).forEach(function (radio) {
        const label = radio.closest(".rr-compact-pick");
        if (!label) return;
        label.classList.toggle("is-selected", radio.checked);
        const icon = label.querySelector(".rr-pick-check i");
        if (icon) {
          icon.className = radio.checked ? "bi bi-check-circle-fill" : "bi bi-circle";
        }
      });
    }

    function getSelectedVehicle() {
      const checked = document.querySelector(".js-hero-vehicle:checked");
      return checked
        ? { value: checked.value, label: checked.dataset.label || checked.value }
        : { value: "FOUR_WHEELER", label: "Four-Wheeler" };
    }

    function syncCategoryUI(catId, source) {
      const heroInput = document.querySelector(`.js-hero-category[data-cat-id="${catId}"]`);
      const pricingBtn = document.querySelector(`.rr-pricing-item[data-cat-id="${catId}"]`);
      const refEl = heroInput || pricingBtn;
      if (!refEl) return;

      if (heroInput && source !== "hero") {
        heroInput.checked = true;
      }
      updatePickCards(".js-hero-category");
      updatePickCards(".js-hero-vehicle");

      document.querySelectorAll(".rr-pricing-item").forEach(function (btn) {
        btn.classList.toggle("is-active", btn.dataset.catId === String(catId));
      });

      const catName = refEl.dataset.catName || "";
      const catDesc = refEl.dataset.catDesc || "";
      const reqQuote = refEl.dataset.requiresQuotation === "true";
      const priceLabel = refEl.dataset.priceLabel || "";
      const iconCls = (pricingBtn && pricingBtn.dataset.catIcon) || "bi-tools";
      const veh = getSelectedVehicle();

      if (previewBox) {
        previewBox.classList.add("is-updating");
        setTimeout(function () {
          if (previewTitle) previewTitle.textContent = "SERVICE PREVIEW: " + catName;
          if (previewBadge) {
            previewBadge.textContent = reqQuote ? "Quotation Required" : "Estimate Only";
            previewBadge.className =
              "badge rounded-pill " +
              (reqQuote ? "bg-info-subtle text-info-emphasis" : "bg-warning-subtle text-warning-emphasis");
          }
          if (previewVehicle) previewVehicle.textContent = veh.label;
          if (previewPrice) previewPrice.textContent = priceLabel;
          if (previewDesc) previewDesc.textContent = catDesc;
          if (proceedText) proceedText.textContent = "Proceed with " + catName + " Request";
          if (proceedBtn) {
            const baseHref = proceedBtn.getAttribute("href").split("?")[0];
            proceedBtn.setAttribute(
              "href",
              `${baseHref}?category_id=${encodeURIComponent(catId)}&vehicle_type=${encodeURIComponent(veh.value)}`
            );
          }
          previewBox.classList.remove("is-updating");
        }, 90);
      }

      if (detailCard) {
        detailCard.classList.add("is-updating");
        setTimeout(function () {
          if (detailTitle) detailTitle.textContent = catName;
          if (detailQuoteNote) {
            detailQuoteNote.textContent = reqQuote
              ? "Requires provider quotation approval before work starts"
              : "Indicative estimate — no quotation step required";
          }
          if (detailDesc) detailDesc.textContent = catDesc;
          if (detailPrice) detailPrice.textContent = priceLabel;
          if (detailIcon) detailIcon.className = "bi " + iconCls;
          if (detailRequestBtn) {
            const baseHref = detailRequestBtn.getAttribute("href").split("?")[0];
            detailRequestBtn.textContent = "Request " + catName + " Service";
            detailRequestBtn.setAttribute(
              "href",
              `${baseHref}?category_id=${encodeURIComponent(catId)}&vehicle_type=${encodeURIComponent(veh.value)}`
            );
          }
          detailCard.classList.remove("is-updating");
        }, 90);
      }
    }

    document.querySelectorAll(".js-hero-vehicle").forEach(function (radio) {
      radio.addEventListener("change", function () {
        const activeCat = document.querySelector(".js-hero-category:checked");
        if (activeCat) syncCategoryUI(activeCat.dataset.catId, "hero");
      });
    });

    document.querySelectorAll(".js-hero-category").forEach(function (radio) {
      radio.addEventListener("change", function () {
        syncCategoryUI(radio.dataset.catId, "hero");
      });
    });

    document.querySelectorAll(".rr-pricing-item").forEach(function (btn) {
      btn.addEventListener("click", function () {
        syncCategoryUI(btn.dataset.catId, "pricing");
      });
    });

    // Road-Style Journey Tracker
    const vanMarker = document.getElementById("roadVanMarker");
    const stepBtns = document.querySelectorAll(".rr-journey-step-btn");
    const vanStops = [
      { left: "10%", top: "54%" },
      { left: "30%", top: "78%" },
      { left: "50%", top: "38%" },
      { left: "70%", top: "70%" },
      { left: "90%", top: "46%" },
    ];
    let activeStepIdx = 0;
    let userPickedStep = false;

    function activateJourneyStep(idx) {
      activeStepIdx = idx;
      stepBtns.forEach(function (b, i) {
        const isActive = i === idx;
        b.classList.toggle("is-active", isActive);
        b.setAttribute("aria-selected", isActive ? "true" : "false");
      });
      if (vanMarker && vanStops[idx]) {
        vanMarker.style.left = vanStops[idx].left;
        vanMarker.style.top = vanStops[idx].top;
      }
    }

    stepBtns.forEach(function (btn, idx) {
      btn.addEventListener("click", function () {
        userPickedStep = true;
        activateJourneyStep(idx);
      });
    });

    if (stepBtns.length > 0 && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setInterval(function () {
        if (userPickedStep) return;
        activateJourneyStep((activeStepIdx + 1) % stepBtns.length);
      }, 3600);
    }

    // For Customers / For Providers Pill Switcher
    const roleTabs = document.querySelectorAll(".js-role-tab");
    roleTabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        const targetId = tab.dataset.target;
        roleTabs.forEach(function (t) {
          const active = t === tab;
          t.classList.toggle("is-active", active);
          t.setAttribute("aria-selected", active ? "true" : "false");
        });
        document.querySelectorAll(".rr-role-panel").forEach(function (panel) {
          panel.classList.toggle("d-none", panel.id !== targetId);
        });
      });
    });

    // Scroll Reveal
    const revealEls = document.querySelectorAll(".rr-scroll-reveal");
    if ("IntersectionObserver" in window && revealEls.length > 0) {
      const observer = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              entry.target.classList.add("is-visible");
              observer.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.12 }
      );
      revealEls.forEach(function (el) {
        observer.observe(el);
      });
    } else {
      revealEls.forEach(function (el) {
        el.classList.add("is-visible");
      });
    }
  }

  window.RoadResQ = {
    applyTheme,
    showToast,
  };

  document.addEventListener("DOMContentLoaded", function () {
    initTheme();
    initConfirmForms();
    initLoadingForms();
    initSelectableCards();
    initLandingPage();
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(function () {});
    }
  });
})();
