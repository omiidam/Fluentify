/* Fluentify informational pages — search, filtering and the contact form.

   Loaded only on the pages that need it (help centre, journal, resources,
   contact). Everything here is progressive enhancement: with JavaScript off,
   every answer is a visible <details>, every resource is a link, and the
   contact form still shows what it can and cannot do.

   No network calls except the contact form's optional endpoint, which is empty
   until a real submission backend is configured in content/support.py. */

(() => {
  "use strict";

  const lang = document.documentElement.lang === "fa" ? "fa" : "en";
  const say = (en, fa) => (lang === "fa" ? fa : en);
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹";
  const num = (value) =>
    lang === "fa" ? String(value).replace(/[0-9]/g, (d) => FA_DIGITS[Number(d)]) : String(value);

  /* Matching is deliberately forgiving for Persian: Arabic yeh and kaf,
     diacritics and the zero-width non-joiner are normalised, so «می‌شود» and
     «میشود» find the same answer. */
  function norm(text) {
    return String(text || "")
      .toLowerCase()
      .replace(/[\u064A\u0649]/g, "\u06CC")
      .replace(/\u0643/g, "\u06A9")
      .replace(/[\u064B-\u065F\u0670]/g, "")
      .replace(/\u200c/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  /* A query matches when it appears in the normalised text, or when it appears
     once the spaces are removed as well — Persian is written both «می‌شود» and
     «می شود», and a learner should not have to guess which one the answer used. */
  function matchesQuery(text, query) {
    if (!query) return true;
    if (text.indexOf(query) !== -1) return true;
    return text.replace(/ /g, "").indexOf(query.replace(/ /g, "")) !== -1;
  }

  /* Plain counter: "{n} answers" where {n} is localised. */
  function setCount(el, visible) {
    if (!el) return;
    el.dataset.visible = String(visible);
    let label = el.dataset.countLabel || "";
    if (lang === "en" && visible === 1) {
      label = label.replace(/entries/, "entry").replace(/resources/, "resource").replace(/answers/, "answer");
    }
    el.textContent = `${num(visible)}${label ? " " + label : ""}`;
  }

  /* --------------------------------------------------------------- FAQ page */
  const faqGroups = $(".faq-groups");
  if (faqGroups) {
    const input = $("#faq-q");
    const countEl = $("#faq-count");
    const chips = $$("[data-faq-cat]");
    const groups = $$("[data-faq-group]");
    const items = $$("[data-faq-item]");
    const empty = faqGroups.parentElement.querySelector(".empty-state");
    const popular = $(".popular");
    let activeCat = "all";

    const apply = () => {
      const query = norm(input ? input.value : "");
      let visible = 0;
      items.forEach((item) => {
        const text = item.dataset.norm || (item.dataset.norm = norm(item.dataset.search));
        const inCat = activeCat === "all" || item.dataset.cat === activeCat;
        const matches = inCat && matchesQuery(text, query);
        item.hidden = !matches;
        if (matches) visible += 1;
        else if (item.querySelector("details[open]")) item.querySelector("details").open = false;
      });
      groups.forEach((group) => {
        const any = $$("[data-faq-item]", group).some((i) => !i.hidden);
        group.hidden = !any;
      });
      const filtering = Boolean(query) || activeCat !== "all";
      if (popular) popular.hidden = filtering;
      if (empty) empty.hidden = visible > 0;
      setCount(countEl, visible);
      // Open the first few hits so a search actually answers something.
      if (query) {
        $$("[data-faq-item]").filter((i) => !i.hidden).slice(0, 4).forEach((i) => {
          const d = i.querySelector("details");
          if (d) d.open = true;
        });
      }
    };

    if (input) {
      input.addEventListener("input", apply);
      input.addEventListener("search", apply);
    }
    $$("[data-clear]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const field = document.getElementById(btn.dataset.clear);
        if (field) {
          field.value = "";
          field.focus();
          apply();
        }
        btn.hidden = true;
      });
    });
    chips.forEach((chip) => {
      chip.addEventListener("click", () => {
        activeCat = chip.dataset.faqCat;
        chips.forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
        apply();
      });
    });
    // Search status is also the live region, so keep the clear button in sync.
    if (input) {
      const clear = $('[data-clear="faq-q"]');
      const sync = () => { if (clear) clear.hidden = !input.value; };
      input.addEventListener("input", sync);
      sync();
    }

    const openFromHash = () => {
      const id = decodeURIComponent(location.hash.replace("#", ""));
      if (!id) return;
      const target = document.getElementById(id);
      if (!target || !target.matches("[data-faq-item]")) return;
      const details = target.querySelector("details");
      if (details) details.open = true;
      target.scrollIntoView({ block: "start" });
    };
    $$("[data-faq-jump]").forEach((link) => {
      link.addEventListener("click", () => {
        const details = document.getElementById(link.dataset.faqJump)?.querySelector("details");
        if (details) details.open = true;
      });
    });
    window.addEventListener("hashchange", openFromHash);
    openFromHash();
  }

  /* ------------------------------------------------------- filters (generic) */
  function wireFilter({ inputSel, chipAttr, itemSel, gridSel, countSel }) {
    const input = $(inputSel);
    const chips = $$(`[${chipAttr}]`);
    const items = $$(itemSel);
    if (!items.length) return null;
    const countEl = $(countSel);
    const grid = $(gridSel);
    const empty = grid && grid.parentElement.querySelector(".empty-state");
    let active = "all";

    const apply = () => {
      const query = norm(input ? input.value : "");
      let visible = 0;
      items.forEach((item) => {
        const inCat = active === "all" || item.dataset.cat === active;
        const text = item.dataset.norm || (item.dataset.norm = norm(item.dataset.search));
        const matches = inCat && matchesQuery(text, query);
        item.hidden = !matches;
        if (matches) visible += 1;
      });
      if (grid) {
        // A group wrapper is hidden when every card inside it is filtered out.
        $$("[data-res-group]", grid).forEach((group) => {
          group.hidden = !$$(itemSel, group).some((i) => !i.hidden);
        });
      }
      if (empty) empty.hidden = visible > 0;
      setCount(countEl, visible);
      return visible;
    };

    if (input) {
      input.addEventListener("input", apply);
      const clear = $(`[data-clear="${input.id}"]`);
      if (clear) {
        clear.addEventListener("click", () => {
          input.value = "";
          input.focus();
          clear.hidden = true;
          apply();
        });
      }
      input.addEventListener("input", () => { if (clear) clear.hidden = !input.value; });
    }
    chips.forEach((chip) => {
      chip.addEventListener("click", () => {
        active = chip.getAttribute(chipAttr);
        chips.forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
        apply();
      });
    });
    return { apply, items };
  }

  if ($("#post-grid")) {
    wireFilter({
      inputSel: "#post-q",
      chipAttr: "data-post-cat",
      itemSel: "[data-post-card]",
      gridSel: "#post-grid",
      countSel: "#post-count",
    });
  }

  /* ------------------------------------------------------------ resources */
  const resRoot = $("#res-groups");
  if (resRoot) {
    const filter = wireFilter({
      inputSel: "#res-q",
      chipAttr: "data-res-cat",
      itemSel: "[data-res-card]",
      gridSel: "#res-groups",
      countSel: "#res-count",
    });
    const sortSel = $("#res-sort");
    const groups = $$("[data-res-group]");

    const sortAll = () => {
      if (!sortSel) return;
      const mode = sortSel.value;
      groups.forEach((group) => {
        const grid = $(".res-grid", group);
        if (!grid) return;
        const cards = $$("[data-res-card]", grid);
        cards.sort((a, b) => {
          if (mode === "title") return (a.dataset.title || "").localeCompare(b.dataset.title || "", lang);
          if (mode === "category") return 0;
          return (b.dataset.updated || "").localeCompare(a.dataset.updated || "");
        });
        cards.forEach((card) => grid.appendChild(card));
      });
      const order = mode === "title"
        ? groups.slice().sort((a, b) =>
            $(".faq-group-head h2", a).textContent.localeCompare($(".faq-group-head h2", b).textContent, lang))
        : groups.slice().sort((a, b) => {
            if (mode === "updated") {
              const latest = (g) => Math.max(0, ...$$("[data-res-card]", g).map((c) => Date.parse(c.dataset.updated || 0)));
              return latest(b) - latest(a);
            }
            return 0;
          });
      // Category order is the document order the build produced.
      order.forEach((g) => resRoot.appendChild(g));
    };
    if (sortSel) {
      sortSel.addEventListener("change", () => { sortAll(); if (filter) filter.apply(); });
      sortAll();
    }
  }

  /* --------------------------------------------------------------- contact */
  const form = $("#contact-form");
  if (!form) return;

  const status = $("#ct-status");
  const panel = $("#ct-panel");
  const payloadBox = $("#ct-payload");
  const issueLink = $("#ct-issue");
  const submit = $("#ct-submit");
  const copyBtn = $("#ct-copy");
  const copyStatus = $("#ct-copy-status");
  const honeypot = $("#ct-website");
  const MIN_GAP = Number(form.dataset.minInterval || 30000);
  const RATE_KEY = "fluentify.site.contact.last";

  const fields = {
    name: { el: $("#ct-name"), err: $("#ct-name-error") },
    email: { el: $("#ct-email"), err: $("#ct-email-error") },
    category: { el: $("#ct-category"), err: $("#ct-category-error") },
    message: { el: $("#ct-message"), err: $("#ct-message-error") },
    consent: { el: $("#ct-consent"), err: $("#ct-consent-error") },
  };

  const messages = {
    name: say("Please write the name we should reply to.", "نامی را بنویسید که باید پاسخش را بدهیم."),
    email: say("That email address does not look complete.", "این نشانی ایمیل کامل به نظر نمی‌رسد."),
    category: say("Choose the category that fits best.", "دسته‌ای را انتخاب کنید که بیشتر می‌خورد."),
    message: say("Please write at least 20 characters.", "دست‌کم ۲۰ نویسه بنویسید."),
    consent: say("Please confirm you understand how the message is delivered.",
                "تأیید کنید که می‌دانید پیام چگونه رسانده می‌شود."),
  };

  function setError(key, message) {
    const { el, err } = fields[key];
    if (!el || !err) return;
    err.textContent = message || "";
    err.hidden = !message;
    if (message) el.setAttribute("aria-invalid", "true");
    else el.removeAttribute("aria-invalid");
  }

  function clearErrors() {
    Object.keys(fields).forEach((key) => setError(key, ""));
  }

  function validate() {
    clearErrors();
    let firstBad = null;
    const name = fields.name.el.value.trim();
    const email = fields.email.el.value.trim();
    const category = fields.category.el.value;
    const message = fields.message.el.value.trim();

    if (name.length < 2) { setError("name", messages.name); firstBad = firstBad || fields.name.el; }
    if (!/^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/.test(email)) {
      setError("email", messages.email); firstBad = firstBad || fields.email.el;
    }
    if (!category) { setError("category", messages.category); firstBad = firstBad || fields.category.el; }
    if (message.length < 20) { setError("message", messages.message); firstBad = firstBad || fields.message.el; }
    if (!fields.consent.el.checked) {
      setError("consent", messages.consent); firstBad = firstBad || fields.consent.el;
    }
    if (firstBad) {
      firstBad.focus();
      sayStatus(say("Check the highlighted fields.", "فیلدهای مشخص‌شده را بررسی کنید."), "error");
      return null;
    }
    return { name, email, category, message };
  }

  function sayStatus(text, tone) {
    if (!status) return;
    status.textContent = text;
    status.className = "form-status" + (tone ? " " + tone : "");
  }

  function categoryLabel(value) {
    const option = fields.category.el.querySelector(`option[value="${value}"]`);
    return option ? option.textContent : value;
  }

  function compose(data) {
    return [
      say("Fluentify contact form", "فرم تماس Fluentify"),
      "",
      say("Category", "دسته") + ": " + categoryLabel(data.category),
      say("Name", "نام") + ": " + data.name,
      say("Email", "ایمیل") + ": " + data.email,
      "",
      data.message,
    ].join("\n");
  }

  function showPanel(text, data) {
    if (payloadBox) payloadBox.value = text;
    if (issueLink) {
      const title = `[Contact] ${categoryLabel(data.category)}`;
      const body = text.split("\n").filter((line) => !/^Email:/.test(line)).join("\n") +
        "\n\n— " + say("Sent from the Fluentify contact form.", "فرستاده‌شده از فرم تماس Fluentify.");
      issueLink.href = `${form.dataset.issues}?title=${encodeURIComponent(title)}&body=${encodeURIComponent(body)}`;
    }
    if (panel) {
      panel.hidden = false;
      panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }

  function tooSoon() {
    try {
      const last = Number(localStorage.getItem(RATE_KEY) || 0);
      const elapsed = Date.now() - last;
      if (elapsed < MIN_GAP) return Math.ceil((MIN_GAP - elapsed) / 1000);
    } catch (e) { /* storage off: no local limit */ }
    return 0;
  }

  function markAttempt() {
    try { localStorage.setItem(RATE_KEY, String(Date.now())); } catch (e) { /* ignore */ }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit && submit.getAttribute("aria-busy") === "true") return;

    if (honeypot && honeypot.value) return;

    const data = validate();
    if (!data) return;

    const text = compose(data);
    const endpoint = form.dataset.endpoint;

    if (endpoint) {
      const wait = tooSoon();
      if (wait) {
        sayStatus(say(`Please wait ${wait} seconds before sending another message.`,
                      `پیش از فرستادن پیام دیگری ${num(wait)} ثانیه صبر کنید.`), "error");
        return;
      }
      if (submit) {
        submit.setAttribute("aria-busy", "true");
        submit.disabled = true;
      }
      sayStatus(say("Sending…", "در حال فرستادن…"));
      try {
        const response = await fetch(endpoint, {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({
            name: data.name,
            email: data.email,
            category: data.category,
            message: data.message,
          }),
        });
        if (!response.ok) throw new Error(String(response.status));
        markAttempt();
        if (panel) panel.hidden = true;
        sayStatus(say("Your message was received. Thank you.", "پیام شما دریافت شد. سپاسگزاریم."), "ok");
        form.reset();
        if (copyStatus) copyStatus.textContent = "";
      } catch (error) {
        // The transport failed. Never claim delivery; offer the local fallback.
        sayStatus(say("The message could not be sent. Nothing was delivered — you can copy it below and send it yourself.",
                      "پیام فرستاده نشد. چیزی تحویل داده نشد — می‌توانید پایین رونوشت بگیرید و خودتان بفرستید."), "error");
        showPanel(text, data);
      } finally {
        if (submit) {
          submit.removeAttribute("aria-busy");
          submit.disabled = false;
        }
      }
      return;
    }

    // No backend is configured: prepare the message and say exactly that.
    if (panel) panel.hidden = false;
    showPanel(text, data);
    sayStatus(say("Your message is prepared below — nothing has been sent yet.",
                  "پیام شما پایین آماده شده — هنوز چیزی فرستاده نشده."));
    if (copyStatus) copyStatus.textContent = "";
  });

  if (copyBtn && payloadBox) {
    copyBtn.addEventListener("click", async () => {
      const text = payloadBox.value;
      try {
        await navigator.clipboard.writeText(text);
        if (copyStatus) copyStatus.textContent = say("Copied. Paste it into an email or an issue.", "رونوشت شد. آن را در ایمیل یا ISSUE بچسبانید.");
      } catch (e) {
        payloadBox.focus();
        payloadBox.select();
        try {
          document.execCommand("copy");
          if (copyStatus) copyStatus.textContent = say("Copied.", "رونوشت شد.");
        } catch (err) {
          if (copyStatus) copyStatus.textContent = say("Select the text above and copy it manually.", "متن بالا را انتخاب و دستی رونوشت کنید.");
        }
      }
    });
  }
})();
