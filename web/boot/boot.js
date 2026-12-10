var Boot = (() => {
  const noop = { say() {}, step() {}, ready() {}, hide() {} };
  const el = document.getElementById("boot");
  if (!el)
    return noop;
  const frame = typeof requestAnimationFrame === "function" ? requestAnimationFrame : (fn) => setTimeout(fn, 16);
  frame(() => frame(() => document.documentElement.classList.add("boot-lit")));
  const FLOOR_MS = 5000;
  const CEILING_MS = 8000;
  const fill = document.getElementById("bootfill");
  const pct = document.getElementById("bootpct");
  const adultFill = document.getElementById("bootfilladult");
  const adultPct = document.getElementById("bootpctadult");
  const bead = document.querySelector(".boot-bead");
  const progressbar = document.querySelector(".progress-track");
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
  const holdStill = /[?&]boot=hold\b/.test((window.location || {}).search || "");
  let gone = false;
  let floorUp = false;
  let dataIn = false;
  let deadline = 0;
  let target = 0;
  let shown = 0;
  let timer = 0;
  let last = 0;
  let lastPct = -1;
  function paint() {
    const scale = "scaleX(" + shown + ")";
    if (fill)
      fill.style.transform = scale;
    if (adultFill)
      adultFill.style.transform = scale;
    if (bead)
      bead.style.left = shown * 100 + "%";
    if (progressbar)
      progressbar.setAttribute("aria-valuenow", String(Math.round(shown * 100)));
    if (!pct)
      return;
    const n = Math.round(shown * 100);
    if (n === lastPct)
      return;
    lastPct = n;
    const label = n + "%";
    if (adultPct) {
      adultPct.textContent = label;
      adultPct.classList.remove("tick");
      adultPct.offsetWidth;
      adultPct.classList.add("tick");
    }
    if (pct) {
      pct.textContent = label;
      pct.classList.remove("tick");
      pct.offsetWidth;
      pct.classList.add("tick");
    }
  }
  function tick() {
    timer = 0;
    const now = performance.now();
    const dt = last ? Math.min(400, now - last) : 16;
    last = now;
    const gap = target - shown;
    if (gap < 0.0006) {
      shown = target;
      paint();
      maybe();
      return;
    }
    shown += gap * (1 - Math.pow(0.5, dt / 90));
    paint();
    timer = setTimeout(tick, 16);
  }
  function aim(next) {
    const want = Number.isFinite(next) ? next : 0;
    target = Math.max(target, Math.min(1, Math.max(0, want)));
    if (gone)
      return;
    if (calm.matches) {
      shown = target;
      paint();
      maybe();
      return;
    }
    if (!timer && shown !== target) {
      last = 0;
      timer = setTimeout(tick, 0);
    }
  }
  paint();
  function hide() {
    if (gone)
      return;
    gone = true;
    if (holdStill)
      return;
    clearTimeout(timer);
    timer = 0;
    clearTimeout(deadline);
    const kid = document.documentElement.dataset.band === "kids";
    const app = document.querySelector(".app");
    if (!kid && app) {
      app.classList.add("boot-settle");
      setTimeout(() => app.classList.remove("boot-settle"), 1500);
    }
    el.classList.add("gone");
    const lift = kid ? 0 : 660;
    setTimeout(() => {
      if (el.parentNode)
        el.parentNode.removeChild(el);
    }, kid ? 400 : 1250);
    setTimeout(() => {
      try {
        ChatFox.mount();
      } catch (e) {}
      try {
        composerFocus();
      } catch (e) {}
    }, lift);
  }
  function maybe() {
    if (floorUp && dataIn && shown >= 1)
      hide();
  }
  setTimeout(() => {
    floorUp = true;
    maybe();
  }, FLOOR_MS);
  deadline = setTimeout(hide, CEILING_MS);
  window.addEventListener("error", hide);
  window.addEventListener("unhandledrejection", hide);
  return {
    say() {},
    step(done, total) {
      if (!total || total <= 0) {
        aim(0);
        return;
      }
      aim(Math.min(1, Math.max(0, done) / total));
    },
    ready() {
      dataIn = true;
      maybe();
    },
    hide
  };
})();
