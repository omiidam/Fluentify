/* Fluentify website accounts.

   The application keeps its account on the device, in localStorage, behind a
   PBKDF2-SHA256 hash. This website has no server either, so it does the same
   thing in the same way: same four-part password policy, same weak-password
   list, same 150,000 iterations, same seven-day sliding session. The record is
   named `fluentify.site.*` rather than `fluentify.*` so it can never be mistaken
   for the app's record, and the two are deliberately not interchangeable until a
   shared identity service exists.

   This is not a security boundary against someone who controls the browser —
   nobody can build one out of localStorage — and the account area holds nothing
   worth stealing. It is a correct, honest implementation of the only identity
   model this product has today. */

(() => {
  "use strict";

  const ACCOUNT = "fluentify.site.account.v1";
  const SESSION = "fluentify.site.session.v1";
  const RECOVERY = "fluentify.site.recovery.v1";
  const THROTTLE = "fluentify.site.attempts.v1";

  const DAY = 86400000;
  const DAYS = 7;
  const ITER = 150000;
  const MIN_PASS = 8;
  const MAX_PASS = 128;

  const lang = document.documentElement.lang === "fa" ? "fa" : "en";
  const say = (en, fa) => (lang === "fa" ? fa : en);

  const $ = (id) => document.getElementById(id);
  const read = (key, fallback) => {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (e) {
      return fallback;
    }
  };
  const write = (key, value) => {
    try {
      localStorage.setItem(key, JSON.stringify(value));
      return true;
    } catch (e) {
      return false;
    }
  };
  const drop = (key) => {
    try {
      localStorage.removeItem(key);
    } catch (e) {
      /* storage disabled */
    }
  };

  /* ------------------------------------------------------------- crypto */
  const b64 = (bytes) => btoa(String.fromCharCode.apply(null, Array.from(bytes)));
  const unb64 = (text) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
  const canHash = () => !!(window.crypto && crypto.subtle && crypto.getRandomValues);

  async function derive(password, salt, iterations) {
    const key = await crypto.subtle.importKey(
      "raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveBits"]
    );
    const bits = await crypto.subtle.deriveBits(
      { name: "PBKDF2", salt: unb64(salt), iterations, hash: "SHA-256" }, key, 256
    );
    return b64(new Uint8Array(bits));
  }

  const newSalt = () => {
    const bytes = new Uint8Array(16);
    crypto.getRandomValues(bytes);
    return b64(bytes);
  };

  /* --------------------------------------------------- the password rule
     Identical to the app's. A website that let someone choose a weaker
     password than the app would be training people into a weaker habit. */
  const RULES = [
    ["length", say("At least 8 characters", "دست‌کم ۸ نویسه")],
    ["case", say("Upper and lower case", "حرف بزرگ و کوچک")],
    ["digits", say("Letters and numbers", "حرف و رقم")],
    ["special", say("One of @ # $ % !", "یکی از @ # $ % !")],
  ];

  function ruleCheck(pass) {
    const p = String(pass || "");
    const latin = /[A-Za-z]/.test(p);
    return {
      length: p.length >= MIN_PASS && p.length <= MAX_PASS,
      case: latin ? /[A-Z]/.test(p) && /[a-z]/.test(p) : p.length > 0,
      digits: /[A-Za-z\u0600-\u06FF]/.test(p) && /[0-9]/.test(p),
      special: /[@#$%!]/.test(p),
    };
  }

  const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/;
  const USER_RE = /^[a-zA-Z0-9._-]{3,32}$/;

  const WEAK = [
    "password", "passw0rd", "passwordpassword", "qwerty", "qwertyuiop",
    "letmein", "welcome", "iloveyou", "admin", "administrator", "monkey",
    "dragon", "sunshine", "princess", "football", "baseball", "superman",
    "trustnoone", "abc123", "abcdefghijk", "123456789012", "1234567890123",
    "qwertyuiopas", "asdfghjklzxc", "zxcvbnmasdf", "correcthorsebattery",
    "changeme", "secretpassword", "mypassword", "thisismypassword",
    "fluentify", "iraniraniran", "iran123456789", "tehran1234567",
  ];

  function leetFold(pass) {
    let raw = String(pass).toLowerCase();
    const tail = raw.match(/\d{2,}$/);
    if (tail && raw.length - tail[0].length >= 3) raw = raw.slice(0, -tail[0].length);
    return raw
      .replace(/[0]/g, "o").replace(/[1!|]/g, "l").replace(/[3]/g, "e")
      .replace(/[4@]/g, "a").replace(/[5$]/g, "s").replace(/[7]/g, "t")
      .replace(/[^a-z0-9\u0600-\u06FF]/g, "");
  }

  function passForms(pass) {
    const raw = String(pass).toLowerCase();
    const plain = raw.replace(/[^a-z0-9\u0600-\u06FF]/g, "");
    return [plain, plain.replace(/\d+$/, ""), leetFold(pass)];
  }

  function passwordProblem(pass, user, name) {
    const p = String(pass || "");
    if (p.length < MIN_PASS) return say("Password: at least 8 characters.", "گذرواژه: دست‌کم ۸ نویسه.");
    if (p.length > MAX_PASS) return say("Password: 128 characters at most.", "گذرواژه: حداکثر ۱۲۸ نویسه.");
    const forms = passForms(p);
    if (!forms[0]) return say("Choose a password, not punctuation.", "گذرواژه‌ای انتخاب کن، نه فقط نشانه.");
    for (const form of forms) {
      if (form && WEAK.indexOf(form) !== -1) {
        return say("That password is on every list a cracker tries first. Pick another.",
                   "این گذرواژه در اولین فهرستی است که هر نفوذگر امتحان می‌کند؛ یکی دیگر انتخاب کن.");
      }
    }
    if (/^(.)\1+$/.test(p)) return say("One repeated character is not a password.", "یک نویسهٔ تکراری گذرواژه نیست.");
    const u = leetFold(user || "");
    if (u.length >= 3 && forms[0].indexOf(u) !== -1) {
      return say("Do not build the password out of your username.", "گذرواژه را از نام کاربری نساز.");
    }
    const parts = String(name || "").toLowerCase().split(/\s+/).map(leetFold).filter((w) => w.length >= 3);
    for (const part of parts) {
      if (forms[0].indexOf(part) !== -1) {
        return say("Do not build the password out of your name.", "گذرواژه را از نام خودت نساز.");
      }
    }
    if (/^(.{2,6})\1+$/.test(p)) {
      return say("A repeated pattern is easy to guess. Use a phrase instead.",
                 "الگوی تکراری حدس‌زدنی است؛ یک عبارت به کار ببر.");
    }
    const rules = ruleCheck(p);
    const missing = RULES.filter(([key]) => !rules[key]).map(([, text]) => text.toLowerCase());
    if (missing.length) {
      return say("Password: also needs " + missing.join(", ") + ".",
                 "گذرواژه باید حرف بزرگ و کوچک، حرف و رقم، و یکی از @#$%! را داشته باشد.");
    }
    return null;
  }

  function paintMeter(pass, meterId, rulesId) {
    const meter = $(meterId);
    const list = $(rulesId);
    const res = ruleCheck(pass);
    const weak = passwordProblem(pass, "", "") ? 0 : 1;
    if (meter) {
      const bars = meter.querySelectorAll("i");
      let score = RULES.filter(([key]) => res[key]).length;
      if (!weak) score = 0;
      bars.forEach((bar, i) => bar.classList.toggle("on", i < score && !!pass));
    }
    if (list) {
      Array.from(list.children).forEach((li, i) => {
        li.classList.toggle("on", !!res[RULES[i][0]]);
      });
    }
  }

  /* ------------------------------------------------------------- session */
  const sessionLeft = (session, now) =>
    session && typeof session.seen === "number" ? Math.max(0, session.seen + DAYS * DAY - now) : 0;
  const sessionOpen = (session, now) => sessionLeft(session, now) > 0;

  function currentSession() {
    const session = read(SESSION, null);
    if (!sessionOpen(session, Date.now())) {
      if (session) drop(SESSION);
      return null;
    }
    return session;
  }

  function touch() {
    const session = currentSession();
    if (!session) return;
    if (Date.now() - (session.seen || 0) < 60000) return;
    session.seen = Date.now();
    write(SESSION, session);
  }

  function signIn(account) {
    const now = Date.now();
    write(SESSION, { user: account.user, seen: now });
    authRef.current = account;
  }

  const authRef = { current: null };

  /* ------------------------------------------------------------- helpers */
  function showError(id, message) {
    const box = $(id);
    if (!box) return;
    box.textContent = message;
    box.classList.add("show");
  }
  function clearError(id) {
    const box = $(id);
    if (!box) return;
    box.textContent = "";
    box.classList.remove("show");
  }
  function field(inputId, invalid) {
    const el = $(inputId);
    if (el) el.setAttribute("aria-invalid", invalid ? "true" : "false");
  }

  /* The message under the field, so a screen reader hears it next to the input
     it belongs to. An empty string clears both the text and aria-invalid. */
  function fieldError(inputId, message) {
    const box = $(inputId + "-msg");
    if (box) box.textContent = message || "";
    const el = $(inputId);
    if (el) el.setAttribute("aria-invalid", message ? "true" : "false");
  }

  /* One button state for every auth form: disabled, announced busy, label
     swapped, and the original label put back when a request fails. */
  function busy(button, on) {
    if (!button) return;
    if (!button.dataset.idle) button.dataset.idle = button.innerHTML;
    button.disabled = !!on;
    button.setAttribute("aria-busy", on ? "true" : "false");
    if (on) button.textContent = button.dataset.busyLabel || button.textContent;
    else button.innerHTML = button.dataset.idle;
  }

  /* Only the site's own account destinations are honoured. A crafted ?next=
     cannot send a freshly signed-in visitor to another origin. */
  const NEXT_ALLOWED = ["/account/", "/fa/account/", "/checkout/", "/fa/checkout/"];
  function safeNext(fallback) {
    try {
      const next = new URLSearchParams(location.search).get("next");
      return next && NEXT_ALLOWED.indexOf(next) !== -1 ? next : fallback;
    } catch (e) {
      return fallback;
    }
  }

  function watchCaps(inputId, hintId) {
    const input = $(inputId);
    const hint = $(hintId);
    if (!input || !hint) return;
    const update = (event) => {
      if (typeof event.getModifierState !== "function") return;
      hint.hidden = !event.getModifierState("CapsLock");
    };
    input.addEventListener("keydown", update);
    input.addEventListener("keyup", update);
    input.addEventListener("blur", () => { hint.hidden = true; });
  }

  const FIELD_RULES = {
    "su-name": (v) => (v.trim().length >= 2 && !/[\d<>]/.test(v)
      ? "" : say("Enter your full name, without digits.", "نام و نام خانوادگی را بدون رقم وارد کنید.")),
    "su-user": (v) => (USER_RE.test(v.trim())
      ? "" : say("3–32 letters, digits, dot, dash or underscore.", "۳ تا ۳۲ حرف یا رقم، نقطه، خط تیره یا زیرخط.")),
    "su-email": (v) => (v.trim().length <= 254 && EMAIL_RE.test(v.trim())
      ? "" : say("That does not look like an email address.", "این شکل یک نشانی ایمیل نیست.")),
    "su-age": (v) => {
      const n = Number(v);
      return Number.isInteger(n) && n >= 0 && n <= 120
        ? "" : say("Enter a whole number from 0 to 120.", "سن را به‌صورت عددی بین ۰ تا ۱۲۰ بنویسید.");
    },
    "su-pass2": (v) => (v === ($("su-pass") ? $("su-pass").value : "")
      ? "" : say("The two passwords do not match.", "دو گذرواژه یکسان نیستند.")),
    "si-user": (v) => (v.indexOf("@") === -1 || EMAIL_RE.test(v.trim())
      ? "" : say("That does not look like an email address.", "این شکل یک نشانی ایمیل نیست.")),
  };

  /* Validate on blur, never on mount, and only once something was typed. */
  function wireFieldHints() {
    Object.keys(FIELD_RULES).forEach((id) => {
      const el = $(id);
      if (!el) return;
      el.addEventListener("blur", () => {
        if (!el.value.trim()) { fieldError(id, ""); return; }
        fieldError(id, FIELD_RULES[id](el.value));
      });
      el.addEventListener("input", () => {
        if (el.getAttribute("aria-invalid") === "true") fieldError(id, FIELD_RULES[id](el.value));
      });
    });
  }

  function throttled() {
    const record = read(THROTTLE, { hits: [], until: 0 });
    const now = Date.now();
    if (record.until > now) return Math.ceil((record.until - now) / 60000);
    return 0;
  }
  function noteFailure() {
    const now = Date.now();
    const record = read(THROTTLE, { hits: [], until: 0 });
    record.hits = (record.hits || []).filter((t) => now - t < 600000);
    record.hits.push(now);
    if (record.hits.length >= 5) record.until = now + 300000;
    write(THROTTLE, record);
  }
  function clearFailures() {
    drop(THROTTLE);
  }

  /* ---------------------------------------------------------------- pages */
  function wireSignup() {
    const form = $("signup-form");
    if (!form) return;
    const pass = $("su-pass");
    const age = $("su-age");
    const guardianBlock = $("guardian-block");

    const update = () => {
      paintMeter(pass.value, "su-meter", "su-rules");
      const ageValue = Number(age.value);
      const isChild = age.value !== "" && Number.isFinite(ageValue) && ageValue < 15;
      if (guardianBlock) guardianBlock.hidden = !isChild;
    };
    pass.addEventListener("input", update);
    age.addEventListener("input", update);

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (form.dataset.sending === "1") return;
      form.dataset.sending = "1";
      const button = form.querySelector("[type=submit]");
      busy(button, true);
      clearError("su-error");
      ["su-name", "su-user", "su-email", "su-age", "su-pass", "su-pass2"].forEach((id) => {
        field(id, false);
        fieldError(id, "");
      });
      try {

      if (!canHash()) {
        showError("su-error", say(
          "This browser does not expose the cryptography this account needs. Use a current browser over HTTPS.",
          "این مرورگر رمزنگاری لازم برای این حساب را در دسترس نمی‌گذارد. از مرورگری به‌روز روی HTTPS استفاده کنید."
        ));
        return;
      }
      if (read(ACCOUNT, null)) {
        showError("su-error", say(
          "An account already exists in this browser. Sign in instead.",
          "در این مرورگر از پیش حسابی هست. به‌جای آن وارد شوید."
        ));
        return;
      }

      const name = $("su-name").value.trim().replace(/\s+/g, " ");
      const user = $("su-user").value.trim();
      const email = $("su-email").value.trim();
      const ageRaw = $("su-age").value.trim();
      const ageValue = Number(ageRaw);
      const password = pass.value;
      const confirm = $("su-pass2").value;

      if (name.length < 2 || /[\d<>]/.test(name)) {
        field("su-name", true);
        showError("su-error", say("Enter your full name, without digits.", "نام و نام خانوادگی را بدون رقم وارد کنید."));
        return;
      }
      if (!USER_RE.test(user)) {
        field("su-user", true);
        showError("su-error", say("Username: 3–32 letters, digits, dot, dash or underscore.",
                                  "نام کاربری: ۳ تا ۳۲ حرف یا رقم، نقطه، خط تیره یا زیرخط."));
        return;
      }
      if (email.length > 254 || !EMAIL_RE.test(email)) {
        field("su-email", true);
        showError("su-error", say("That does not look like an email address.", "این شکل یک نشانی ایمیل نیست."));
        return;
      }
      if (!Number.isInteger(ageValue) || ageValue < 0 || ageValue > 120) {
        field("su-age", true);
        showError("su-error", say("Enter your age as a whole number from 0 to 120.",
                                  "سن را به‌صورت عددی درست بین ۰ تا ۱۲۰ بنویسید."));
        return;
      }
      const problem = passwordProblem(password, user, name);
      if (problem) {
        field("su-pass", true);
        showError("su-error", problem);
        return;
      }
      if (password !== confirm) {
        field("su-pass2", true);
        showError("su-error", say("The two passwords do not match.", "دو گذرواژه یکسان نیستند."));
        return;
      }
      const isChild = ageValue < 15;
      if (isChild && !$("su-guardian").checked) {
        showError("su-error", say(
          "A child's account needs a parent or guardian's confirmation.",
          "حساب کودک به تأیید والد یا سرپرست نیاز دارد."
        ));
        return;
      }
      if (!$("su-terms").checked) {
        showError("su-error", say("Please accept the terms and the privacy policy.",
                                  "لطفاً شرایط استفاده و سیاست حفظ حریم خصوصی را بپذیرید."));
        return;
      }

      const salt = newSalt();
      const hash = await derive(password, salt, ITER);
      const account = {
        name, user, email,
        age: ageValue,
        band: isChild ? "kids" : "adults",
        guardian: !!isChild,
        salt, hash, iter: ITER,
        created: Date.now(),
        verified: false,
      };
      if (!write(ACCOUNT, account)) {
        showError("su-error", say(
          "This browser refused to store the account. Private browsing often does that.",
          "این مرورگر از ذخیرهٔ حساب خودداری کرد. مرور ناشناس اغلب همین کار را می‌کند."
        ));
        return;
      }
      signIn(account);
      form.dataset.redirecting = "1";
      button.dataset.busyLabel = say("Account created", "حساب ساخته شد");
      button.textContent = say("Account created", "حساب ساخته شد");
      const ok = $("su-ok");
      if (ok) {
        ok.textContent = say("Account created. Opening your account…", "حساب ساخته شد. در حال باز کردن حساب…");
        ok.hidden = false;
      }
      setTimeout(() => {
        location.href = safeNext(document.documentElement.dataset.accountUrl || "/account/");
      }, 600);
      } finally {
        if (form.dataset.redirecting !== "1") {
          form.dataset.sending = "";
          busy(button, false);
        }
      }
    });

    if ($("su-pass")) update();
  }

  function wireSignin() {
    const form = $("signin-form");
    if (!form) return;
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (form.dataset.sending === "1") return;
      form.dataset.sending = "1";
      const button = form.querySelector("[type=submit]");
      busy(button, true);
      clearError("si-error");
      field("si-user", false);
      field("si-pass", false);
      try {

      const wait = throttled();
      if (wait) {
        showError("si-error", say(
          `Too many attempts. Try again in about ${wait} minute${wait === 1 ? "" : "s"}.`,
          `تلاش‌های بیش از حد. حدود ${wait} دقیقهٔ دیگر دوباره تلاش کنید.`
        ));
        return;
      }
      const account = read(ACCOUNT, null);
      const who = $("si-user").value.trim();
      const password = $("si-pass").value;
      const generic = say("That username and password do not match an account in this browser.",
                          "این نام کاربری و گذرواژه با حسابی در این مرورگر نمی‌خواند.");
      if (!account || !who || !password) {
        showError("si-error", generic);
        return;
      }
      const match = who.toLowerCase();
      if (account.user.toLowerCase() !== match && account.email.toLowerCase() !== match) {
        noteFailure();
        showError("si-error", generic);
        return;
      }
      const hash = await derive(password, account.salt, account.iter || ITER);
      if (hash !== account.hash) {
        noteFailure();
        showError("si-error", generic);
        return;
      }
      clearFailures();
      signIn(account);
      form.dataset.redirecting = "1";
      button.dataset.busyLabel = say("Signed in", "وارد شدید");
      button.textContent = say("Signed in", "وارد شدید");
      const ok = $("si-ok");
      if (ok) {
        ok.textContent = say("Signed in. Opening your account…", "وارد شدید. در حال باز کردن حساب…");
        ok.hidden = false;
      }
      setTimeout(() => {
        location.href = safeNext(document.documentElement.dataset.accountUrl || "/account/");
      }, 450);
      } finally {
        if (form.dataset.redirecting !== "1") {
          form.dataset.sending = "";
          busy(button, false);
        }
      }
    });
    watchCaps("si-pass", "si-caps");
  }

  function wireForgot() {
    const form = $("forgot-form");
    if (!form) return;
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (form.dataset.sending === "1") return;
      form.dataset.sending = "1";
      const button = form.querySelector("[type=submit]");
      busy(button, true);
      clearError("fp-error");
      const account = read(ACCOUNT, null);
      const user = $("fp-user").value.trim();
      const email = $("fp-email").value.trim();
      const done = $("fp-done");
      const cont = $("fp-continue");
      const generic = say(
        "That username and email do not match an account in this browser.",
        "این نام کاربری و ایمیل با حسابی در این مرورگر نمی‌خواند."
      );
      const ok =
        !!account &&
        user.toLowerCase() === account.user.toLowerCase() &&
        email.toLowerCase() === account.email.toLowerCase();
      if (!ok) {
        noteFailure();
        showError("fp-error", generic);
        form.dataset.sending = "";
        busy(button, false);
        return;
      }
      const ticket = { user: account.user, expires: Date.now() + 15 * 60000 };
      write(RECOVERY, ticket);
      if (done) done.hidden = false;
      if (cont) {
        cont.hidden = false;
        cont.href = document.documentElement.dataset.resetUrl || "/reset-password/";
      }
      signIn(account);
      location.href = (document.documentElement.dataset.resetUrl || "/reset-password/") + "?confirmed=1";
    });
  }

  function wireReset() {
    const form = $("reset-form");
    if (!form) return;
    const account = read(ACCOUNT, null);
    const ticket = read(RECOVERY, null);
    const valid = !!account && !!ticket && ticket.expires > Date.now() &&
      ticket.user.toLowerCase() === account.user.toLowerCase();
    const guest = $("rp-guest");
    const app = $("rp-app");
    if (guest) guest.hidden = valid;
    if (app) app.hidden = !valid;
    if (!valid) return;
    if ($("rp-who")) $("rp-who").textContent = account.user;

    const pass = $("rp-pass");
    pass.addEventListener("input", () => paintMeter(pass.value, "rp-meter", "rp-rules"));
    paintMeter("", "rp-meter", "rp-rules");

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (form.dataset.sending === "1") return;
      form.dataset.sending = "1";
      const button = form.querySelector("[type=submit]");
      busy(button, true);
      clearError("rp-error");
      fieldError("rp-pass", "");
      fieldError("rp-pass2", "");
      const problem = passwordProblem(pass.value, account.user, account.name);
      if (problem) {
        fieldError("rp-pass", problem);
        showError("rp-error", problem);
        form.dataset.sending = "";
        busy(button, false);
        return;
      }
      if (pass.value !== $("rp-pass2").value) {
        fieldError("rp-pass2", say("The two passwords do not match.", "دو گذرواژه یکسان نیستند."));
        showError("rp-error", say("The two passwords do not match.", "دو گذرواژه یکسان نیستند."));
        form.dataset.sending = "";
        busy(button, false);
        return;
      }
      const salt = newSalt();
      const hash = await derive(pass.value, salt, ITER);
      write(ACCOUNT, Object.assign({}, account, { salt, hash, iter: ITER }));
      drop(RECOVERY);
      signIn(read(ACCOUNT, account));
      const ok = $("rp-ok");
      if (ok) ok.hidden = false;
      form.querySelectorAll("input").forEach((input) => { input.value = ""; });
      form.dataset.sending = "";
      busy(button, false);
    });
  }

  function formatDate(stamp) {
    try {
      return new Intl.DateTimeFormat(lang === "fa" ? "fa-IR" : "en-US", {
        year: "numeric", month: "long", day: "numeric",
      }).format(new Date(stamp));
    } catch (e) {
      return new Date(stamp).toISOString().slice(0, 10);
    }
  }

  function wireAccount() {
    const member = $("acct-member");
    if (!member) return;
    const account = read(ACCOUNT, null);
    const session = currentSession();
    const guest = $("acct-guest");

    if (!account || !session) {
      if (guest) guest.hidden = false;
      member.hidden = true;
      return;
    }
    if (guest) guest.hidden = true;
    member.hidden = false;

    const first = (account.name || account.user).split(" ")[0];
    const set = (id, value) => { const el = $(id); if (el) el.textContent = value; };
    set("acct-hello", first);
    set("acct-initials", (account.name || account.user).slice(0, 1).toUpperCase());
    set("acct-email", account.email);
    set("acct-name", account.name);
    set("acct-username", account.user);
    set("acct-email-row", account.email);
    set("acct-experience", account.band === "kids"
      ? say("Fluentify Kids (under 15)", "Fluentify Kids (زیر ۱۵ سال)")
      : say("Fluentify Adults (15 and over)", "Fluentify Adults (۱۵ سال و بالاتر)"));
    set("acct-since", formatDate(account.created || Date.now()));
    const days = Math.max(1, Math.ceil(sessionLeft(session, Date.now()) / DAY));
    set("acct-session", say(`Signed in on this browser · ends in ${days} day${days === 1 ? "" : "s"}`,
                            `وارد شده در این مرورگر · ${days} روز دیگر پایان می‌یابد`));
    set("acct-band", account.band === "kids" ? say("Kids", "کودکان") : say("Adults", "بزرگسالان"));
    set("acct-plan-name", say("Website account — free", "حساب وب‌سایت — رایگان"));
    if (account.band === "kids" && $("acct-kids-note")) $("acct-kids-note").hidden = false;

    const pwForm = $("password-form");
    if (pwForm) {
      pwForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        clearError("cp-error");
        const ok = $("cp-ok");
        if (ok) ok.hidden = true;
        const current = await derive($("cp-current").value, account.salt, account.iter || ITER);
        if (current !== account.hash) {
          showError("cp-error", say("The current password is not right.", "گذرواژهٔ کنونی درست نیست."));
          return;
        }
        const problem = passwordProblem($("cp-new").value, account.user, account.name);
        if (problem) {
          showError("cp-error", problem);
          return;
        }
        if ($("cp-new").value !== $("cp-confirm").value) {
          showError("cp-error", say("The two new passwords do not match.", "دو گذرواژهٔ تازه یکسان نیستند."));
          return;
        }
        const salt = newSalt();
        const hash = await derive($("cp-new").value, salt, ITER);
        write(ACCOUNT, Object.assign({}, account, { salt, hash, iter: ITER }));
        signIn(read(ACCOUNT, account));
        pwForm.reset();
        if (ok) ok.hidden = false;
      });
    }

    const signOut = $("btn-signout");
    if (signOut) {
      signOut.addEventListener("click", () => {
        drop(SESSION);
        location.href = document.documentElement.dataset.signinUrl || "/signin/";
      });
    }

    const del = $("btn-delete");
    if (del) {
      let armed = false;
      let timer = null;
      const hint = $("del-hint");
      del.addEventListener("click", () => {
        if (!armed) {
          armed = true;
          del.textContent = say("Click again to delete", "برای حذف دوباره بزنید");
          if (hint) hint.textContent = say(
            "This removes the account from this browser. Nothing can undo it.",
            "این کار حساب را از این مرورگر پاک می‌کند. چیزی نمی‌تواند آن را برگرداند."
          );
          timer = setTimeout(() => {
            armed = false;
            del.textContent = say("Delete account", "حذف حساب");
            if (hint) hint.textContent = say("You will be asked to confirm.", "از شما تأیید خواسته می‌شود.");
          }, 6000);
          return;
        }
        clearTimeout(timer);
        drop(ACCOUNT);
        drop(SESSION);
        drop(RECOVERY);
        drop(THROTTLE);
        location.href = document.documentElement.dataset.homeUrl || "/";
      });
    }
  }

  /* ---------------------------------------------------------------- init */
  touch();
  window.addEventListener("click", touch, { passive: true });
  window.addEventListener("keydown", touch, { passive: true });

  wireSignup();
  wireSignin();
  wireForgot();
  wireReset();
  wireAccount();
  wireFieldHints();

  /* The header offers the account once one exists, so a returning visitor is
     not asked to sign in to a session that is already open. */
  const sessionLink = document.querySelector("[data-session-link]");
  if (sessionLink) {
    const account = read(ACCOUNT, null);
    if (account && sessionOpen(read(SESSION, null), Date.now())) {
      sessionLink.textContent = say("Your account", "حساب شما");
      sessionLink.href = document.documentElement.dataset.accountUrl || "/account/";
    }
  }
})();
