/* Fluentify Premium access, in the page.
 *
 * The backend is the authority. This module only asks it what this account is
 * and draws that answer: the Vocabulary domains it locked stay visible with a
 * lock, Chat shows the allowance the server returned, and the sheet is the one
 * place a learner asks for Premium. It never unlocks anything.
 */
const Premium = (() => {
  const KEY = 'fluentify.entitlement.v1';
  const API = '/api/v1/me/entitlement';

  const LOCK_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
    'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" ' +
    'aria-hidden="true"><rect x="5" y="10.5" width="14" height="9.5" rx="2.4"/>' +
    '<path d="M8.2 10.5V8a3.8 3.8 0 0 1 7.6 0v2.5"/></svg>';
  const LOCK_BADGE = '<span class="vldomlock" aria-hidden="true">' + LOCK_SVG +
    '<span>Premium</span></span>';

  let ent = null;
  let sheetEl = null;
  let lastFocus = null;

  const LOCK_SVG_TEXT = LOCK_SVG;

  function readCache() {
    try {
      const raw = localStorage.getItem(KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (e) { return null; }
  }

  function writeCache(value) {
    try { localStorage.setItem(KEY, JSON.stringify(value)); } catch (e) { /* private */ }
  }

  function freeShape() {
    return { tier: 'free', premium: false, developer: false,
             sections: { vocabulary: 'limited' },
             preview_fraction: 0.2,
             chat: { allowance: 5, used: 0, remaining: 5, exhausted: false } };
  }

  async function fetchEntitlement() {
    try {
      if (window.Cloud && Cloud.enabled && Cloud.request) {
        const data = await Cloud.request('/me/entitlement', {});
        if (data && data.entitlement) return data.entitlement;
      }
    } catch (e) { /* fall through to the anonymous request */ }
    try {
      const r = await fetch(API, { credentials: 'include',
        headers: { 'Accept': 'application/json' } });
      if (!r.ok) return null;
      const data = await r.json();
      return (data && data.data && data.data.entitlement) || null;
    } catch (e) { return null; }
  }

  function tierOf(e) {
    if (!e) return 'free';
    if (e.tier) return e.tier;
    return e.premium ? 'premium' : 'free';
  }

  function isPremium() {
    const t = tierOf(ent);
    return t === 'premium' || t === 'developer';
  }

  function isKids() {
    return document.body && document.body.classList.contains('kids');
  }

  /* --------------------------------------------------------------- vocab */
  /* The domain cards are drawn by the TypeScript panel. This pass only adds
     the lock the server already decided: a domain with no words sent and a
     `data-locked` flag from the store. Clicks are caught here as well as in
     the store, so a locked card can never open, whatever path reaches it. */
  function paintVocabLocks() {
    if (isKids()) return;
    const locked = isPremium() ? false : true;
    document.querySelectorAll('#vpanel .vldom[data-locked="true"]').forEach((card) => {
      if (!locked) { card.removeAttribute('data-locked'); return; }
      if (card.querySelector('.vldomlock')) return;
      const badge = document.createElement('span');
      badge.innerHTML = LOCK_BADGE;
      const node = badge.firstChild;
      if (node) card.appendChild(node);
      card.setAttribute('aria-label',
        (card.querySelector('.vldomt')?.textContent || 'Domain') + ' — Premium');
    });
  }

  function onVocabClick(ev) {
    if (isKids() || isPremium()) return;
    const card = ev.target.closest && ev.target.closest('#vpanel .vldom[data-locked="true"]');
    if (!card) return;
    ev.preventDefault();
    ev.stopPropagation();
    open('vocabulary');
  }

  /* --------------------------------------------------------------- chat */
  function paintChat() {
    const chat = ent && ent.chat;
    if (!chat) return;
    if (typeof Seed !== 'undefined' && Seed.sync) Seed.sync(chat);
    document.documentElement.dataset.chatTokens = String(chat.allowance);
  }

  function paint() {
    if (!ent) return;
    document.documentElement.dataset.tier = tierOf(ent);
    document.documentElement.dataset.premium = isPremium() ? '1' : '0';
    paintChat();
    document.dispatchEvent(new CustomEvent('fluentify:entitlement',
      { detail: { tier: tierOf(ent), entitlement: ent } }));
  }

  function apply(next, cached) {
    if (!next) return;
    ent = next;
    if (!cached) writeCache({ at: Date.now(), entitlement: next });
    paint();
  }

  async function load() {
    const fresh = await fetchEntitlement();
    if (fresh) { apply(fresh, false); return ent; }
    const cached = readCache();
    if (cached && cached.entitlement) {
      const c = cached.entitlement;
      const until = c.expires_at ? Date.parse(c.expires_at) : 0;
      if (!c.premium || !until || until > Date.now()) { apply(c, true); return ent; }
    }
    apply(freeShape(), false);
    return ent;
  }

  /* --------------------------------------------------------------- sheet */
  function sheetMarkup() {
    return '<div class="prem-card" role="document">' +
      '<div class="prem-head">' +
      '<span class="prem-seal">' + LOCK_SVG + '</span>' +
      '<h2 id="premTitle">Fluentify Premium</h2>' +
      '<p>Every Vocabulary domain, and the full Chat allowance.</p>' +
      '</div><div class="prem-body">' +
      '<p class="prem-why">Free accounts open about one Vocabulary domain in ' +
      'five. Premium opens every domain and keeps your progress exactly as ' +
      'it is.</p>' +
      '<ul class="prem-list">' +
      '<li>All Vocabulary domains, with every word</li>' +
      '<li>25 Chat tokens a day instead of 5</li>' +
      '</ul>' +
      '<p class="prem-fa">با حساب رایگان فقط چند دامنه از واژگان باز است. ' +
      'پریمیوم همهٔ دامنه‌ها و بیست‌وپنج پیام روزانه را باز می‌کند. ' +
      'پیشرفت فعلی‌ات دست‌نخورده می‌ماند.</p>' +
      '<div class="prem-row">' +
      '<button type="button" class="prem-cta">Request Premium</button>' +
      '<button type="button" class="prem-close">Not now</button>' +
      '</div>' +
      '<p class="prem-note-line" data-role="status">Premium starts only after ' +
      'the plan is confirmed. Opening this window does not charge or unlock ' +
      'anything.</p>' +
      '</div></div>';
  }

  function open(reason) {
    if (!sheetEl) {
      sheetEl = document.createElement('div');
      sheetEl.className = 'prem-sheet';
      sheetEl.hidden = true;
      sheetEl.setAttribute('role', 'dialog');
      sheetEl.setAttribute('aria-modal', 'true');
      sheetEl.setAttribute('aria-labelledby', 'premTitle');
      sheetEl.innerHTML = sheetMarkup();
      document.body.appendChild(sheetEl);
      sheetEl.querySelector('.prem-close').addEventListener('click', close);
      sheetEl.addEventListener('click', (ev) => { if (ev.target === sheetEl) close(); });
      document.addEventListener('keydown', (ev) => {
        if (!sheetEl.hidden && ev.key === 'Escape') { ev.stopPropagation(); close(); }
      }, true);
      sheetEl.querySelector('.prem-cta').addEventListener('click', request);
    }
    const reasonLine = sheetEl.querySelector('.prem-why');
    reasonLine.textContent = reason === 'chat'
      ? 'Your free Chat tokens for today are finished. Premium gives you 25 a day.'
      : 'Free accounts open about one Vocabulary domain in five. Premium opens ' +
        'every domain and keeps your progress exactly as it is.';
    lastFocus = document.activeElement;
    sheetEl.hidden = false;
    sheetEl.querySelector('.prem-close').focus();
  }

  function close() {
    if (!sheetEl) return;
    sheetEl.hidden = true;
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  async function request() {
    if (!sheetEl) return;
    const line = sheetEl.querySelector('[data-role="status"]');
    const cta = sheetEl.querySelector('.prem-cta');
    if (typeof Cloud === 'undefined' || !Cloud.enabled || !Cloud.signedIn || !Cloud.signedIn()) {
      line.dataset.tone = '';
      line.textContent = 'Sign in first, then request Premium from your account.';
      const ac = document.getElementById('actoggle');
      if (ac) { close(); ac.click(); }
      return;
    }
    cta.disabled = true;
    line.dataset.tone = '';
    line.textContent = 'Sending…';
    try {
      const data = await Cloud.request('/me/upgrade-request',
        { method: 'POST', body: { note: 'requested from the app' } });
      line.dataset.tone = 'ok';
      line.textContent = 'Request received. Premium starts after the plan is ' +
        'confirmed — nothing is charged by this window.';
      if (data && data.subscription) line.textContent += ' Current plan: ' + data.subscription + '.';
    } catch (e) {
      line.dataset.tone = '';
      line.textContent = 'The request did not go through. Try again when you are online.';
    } finally {
      cta.disabled = false;
    }
  }

  /* ---------------------------------------------------------------- init */
  async function init() {
    apply(freeShape(), true);        // draw the safe answer at once
    document.addEventListener('click', onVocabClick, true);
    const host = document.getElementById('vpanel');
    if (host && window.MutationObserver) {
      new MutationObserver(() => paintVocabLocks()).observe(host, { childList: true, subtree: true });
    }
    await load();
    paintVocabLocks();
    document.addEventListener('fluentify:cloud-signed-in', () => { load(); });
    document.addEventListener('fluentify:cloud-signed-out', () => { apply(freeShape(), false); paintVocabLocks(); });
    window.addEventListener('online', () => { load(); });
  }

  return { init, load, open, close, isPremium, tier: () => tierOf(ent),
           entitlement: () => ent, refresh: load, paintVocabLocks };
})();

window.Premium = Premium;

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => { Premium.init(); }, { once: true });
} else {
  setTimeout(() => { Premium.init(); }, 0);
}
