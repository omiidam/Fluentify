/* Fluentify website — shared behaviour.
   No framework, no analytics, no network calls. Everything here either moves
   the page (nav, reveal, gallery, lightbox) or runs the website account layer
   in auth.js. */

(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ------------------------------------------------------------- header */
  const header = $(".site-header");
  const toggle = $(".nav-toggle");
  const mobile = $("#mobile-nav");

  if (header) {
    const onScroll = () => header.classList.toggle("stuck", window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }
  if (toggle && mobile) {
    toggle.addEventListener("click", () => {
      const open = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!open));
      mobile.classList.toggle("open", !open);
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && mobile.classList.contains("open")) {
        toggle.setAttribute("aria-expanded", "false");
        mobile.classList.remove("open");
        toggle.focus();
      }
    });
  }

  /* ------------------------------------------------------ scroll reveal */
  const revealables = $$(".reveal");
  if (revealables.length) {
    if (reduce || !("IntersectionObserver" in window)) {
      revealables.forEach((el) => el.classList.add("in"));
    } else {
      // Anything already on screen is shown immediately: an observer callback
      // lands a frame or two after paint, and a hero that starts invisible reads
      // as a broken page on a slow device.
      revealables.forEach((el) => {
        const rect = el.getBoundingClientRect();
        if (rect.top < window.innerHeight * 1.05 && rect.bottom > -40) el.classList.add("in");
      });
      const io = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.classList.add("in");
              io.unobserve(entry.target);
            }
          });
        },
        { rootMargin: "0px 0px -8% 0px", threshold: 0.08 }
      );
      revealables.forEach((el) => io.observe(el));
    }
  }

  /* ------------------------------------------------------ gallery tabs */
  $$("[data-gallery]").forEach((group) => {
    const tabs = $$("[role='tab']", group);
    const panels = $$("[role='tabpanel']", group);
    const select = (id, focus) => {
      tabs.forEach((t) => {
        const on = t.dataset.target === id;
        t.setAttribute("aria-selected", on ? "true" : "false");
        t.tabIndex = on ? 0 : -1;
        if (on && focus) t.focus();
      });
      panels.forEach((p) => {
        p.hidden = p.id !== id;
      });
    };
    tabs.forEach((tab, i) => {
      tab.addEventListener("click", () => select(tab.dataset.target, false));
      tab.addEventListener("keydown", (e) => {
        if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
        e.preventDefault();
        const step = e.key === "ArrowRight" ? 1 : -1;
        const next = tabs[(i + step + tabs.length) % tabs.length];
        select(next.dataset.target, true);
      });
    });
  });

  /* ------------------------------------------------- inside walkthrough */
  $$("[data-inside]").forEach((root) => {
    const tabs = $$("[role='tab']", root);
    const slides = $$("[data-shot-img]", root);
    const stage = $("[role='tabpanel']", root);
    if (!tabs.length) return;

    const activate = (tab, focus) => {
      tabs.forEach((t) => {
        const on = t === tab;
        t.setAttribute("aria-selected", on ? "true" : "false");
        t.tabIndex = on ? 0 : -1;
      });
      slides.forEach((s) => {
        s.hidden = s.dataset.shotImg !== tab.dataset.shot;
      });
      if (stage) stage.setAttribute("aria-labelledby", tab.id);
      if (focus) tab.focus();
    };

    tabs.forEach((tab, i) => {
      tab.addEventListener("click", () => activate(tab, false));
      tab.addEventListener("keydown", (e) => {
        const keys = ["ArrowDown", "ArrowUp", "ArrowRight", "ArrowLeft", "Home", "End"];
        if (!keys.includes(e.key)) return;
        e.preventDefault();
        let next;
        if (e.key === "Home") next = tabs[0];
        else if (e.key === "End") next = tabs[tabs.length - 1];
        else {
          const step = e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : -1;
          next = tabs[(i + step + tabs.length) % tabs.length];
        }
        activate(next, true);
      });
    });

  });

  /* ---------------------------------------------------------- lightbox */
  const box = $("#lightbox");
  if (box) {
    const img = $("img", box);
    const cap = $("figcaption", box);
    let lastFocus = null;
    const close = () => {
      box.classList.remove("open");
      box.setAttribute("aria-hidden", "true");
      if (lastFocus) lastFocus.focus();
    };
    document.addEventListener("click", (e) => {
      const shot = e.target.closest("[data-zoom]");
      if (!shot) return;
      e.preventDefault();
      lastFocus = shot;
      const source = shot.querySelector("img") || shot;
      img.src = source.currentSrc || source.src;
      img.alt = source.alt || "";
      const capText = shot.querySelector(".shot-cap b");
      cap.textContent = capText ? capText.textContent : source.alt;
      box.classList.add("open");
      box.setAttribute("aria-hidden", "false");
      $(".lb-close", box).focus();
    });
    box.addEventListener("click", (e) => {
      if (e.target === box || e.target.closest(".lb-close")) close();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && box.classList.contains("open")) close();
    });
  }

  /* --------------------------------------------------- roadmap filters */
  $$("[data-road-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const want = btn.dataset.roadFilter;
      $$("[data-road-filter]").forEach((b) =>
        b.setAttribute("aria-pressed", String(b === btn))
      );
      $$("[data-road-group]").forEach((col) => {
        col.hidden = want !== "all" && col.dataset.roadGroup !== want;
      });
    });
  });

  /* ---------------------------------------------------- password reveal */
  $$("[data-reveal]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const input = document.getElementById(btn.dataset.reveal);
      if (!input) return;
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.textContent = show
        ? btn.dataset.hideLabel || "Hide"
        : btn.dataset.showLabel || "Show";
      btn.setAttribute("aria-pressed", String(show));
    });
  });

  /* ------------------------------------------- language choice memory */
  const langLink = $("[data-lang-switch]");
  if (langLink) {
    try {
      langLink.addEventListener("click", () => {
        localStorage.setItem("fluentify.site.lang", langLink.dataset.langSwitch);
      });
    } catch (e) {
      /* storage disabled: the link still works */
    }
  }

  /* ------------------------------------------------- yearly copy stamp */
  $$("[data-year]").forEach((el) => {
    el.textContent = String(new Date().getFullYear());
  });
})();
