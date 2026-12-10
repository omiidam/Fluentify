/* ---- the paging frame for the four book sections, in TypeScript -------
 * The Python-owned Book module, moved whole: stories, sounds, reading and
 * books are each a book, not a scroll. Their content stays one long flow
 * behind a clipping page, translated one page at a time, with page breaks
 * measured from the flow's own block boundaries and the turn in 3D around
 * the binding edge. Controls that must survive every page are lifted into
 * a pinned strip above the page. Kids are left alone: the frame boots
 * only for adults (ports.isKids()).
 */
import type { ReadingPorts } from './types';

export interface BookApi {
  attach(el: HTMLElement | null, opts?: { pin: string }): unknown;
  boot(): void;
  of(id: string): unknown;
}

export function createBook(ports: ReadingPorts): BookApi {

const reduced = () => !!(window.matchMedia
  && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
const kidsOn = () => ports.isKids();

/* A label is written as English then Persian in one string; the chapter
   name is the English half. */
const pretty = (raw: string | null | undefined) => {
  const m = String(raw || '').match(/^[\s]*([A-Za-z][A-Za-z0-9 ,'’&()\/\u2013-]*)/);
  return m && m[1] ? m[1].replace(/\s+/g, ' ').trim() : '';
};
const title = (txt: string | null | undefined) => String(txt || '').replace(/\b[a-z]/g, (c: string) => c.toUpperCase());
/* "A1" + "Beginner" from either panel's level heading, whichever order the
   heading puts them in. */
const levelName = (sec: Element) => {
  const head = sec.querySelector('.vgroup-head, .glevel-head');
  if (!head) return '';
  const parts: string[] = [];
  [...head.childNodes].forEach((n) => {
    if (n.nodeType === 3) {
      const t = (n.textContent || '').replace(/\s*·\s*$/, '').trim();
      if (t) parts.push(t);
    } else if ((n as HTMLElement).tagName === 'B' && (n.textContent || '').trim()) {
      parts.push((n.textContent || '').trim());
    }
  });
  return parts.join(' · ');
};
const labelOf = (el: Element) => pretty(
  (el.querySelector(':scope > .rdlabel') || {}).textContent
  || (el.querySelector('.rdqhead b') || {}).textContent
  || (el.querySelector('.ghead') || {}).textContent
  || (el.querySelector('.stbadge') || {}).textContent
  || (el.querySelector('.lvl') || {}).textContent);

/* --- chapters: meaning, not pixels -------------------------------------
   Every chapter is a content kind - the story text, the words, the
   exercises, one sounds group - and only the current chapter is shown.
   A chapter that runs past the foot scrolls inside the page, so nothing is
   ever sawn in half and no story is spread over a dozen fragments. */
function chaptersOf(flow: HTMLElement): {name: string; nodes: Element[]}[] {
  const out: {name: string; nodes: Element[]}[] = [];
  const kids = [...flow.children];
  const add = (name: string, node: Element) => {
    const last = out[out.length - 1];
    if (last && last.name === name) last.nodes.push(node);
    else if (name) out.push({name, nodes: [node]});
    else if (last) last.nodes.push(node);
  };

  /* sounds: an introduction, then one page per sound group */
  const phRoot = flow.querySelector('.phpage') as HTMLElement | null;
  if (phRoot) {
    const root = phRoot;
    let intro: Element[] = [];
    [...root.children].forEach((el) => {
      if (el.classList.contains('pgroup')) {
        if (intro.length) { out.push({name: 'Introduction', nodes: intro}); intro = []; }
        out.push({name: labelOf(el) || 'Examples', nodes: [el]});
      } else intro.push(el);
    });
    if (intro.length) out.push({name: 'Introduction', nodes: intro});
    return out;
  }

  /* stories shelf: one chapter per level, the filters and intro on the
     first; the credit line closes the last */
  const cards = flow.querySelector(':scope > .stcards');
  if (cards) {
    const groups: {name: string; nodes: Element[]}[] = [];
    [...cards.children].forEach((card) => {
      const name = title(pretty(
        (card.querySelector('.steyebrow, .lvl, .stbadge') || {}).textContent)
        || 'Stories');
      let g = groups.find((x) => x.name === name);
      if (!g) { g = {name, nodes: []}; groups.push(g); }
      g.nodes.push(card);
    });
    const cut = kids.indexOf(cards);
    const lead = kids.slice(0, cut);
    const tail = kids.slice(cut + 1);
    if (!groups.length) return [{name: 'Stories', nodes: kids}];
    (groups[0] as {name: string; nodes: Element[]}).nodes.unshift(...lead);
    (groups[groups.length - 1] as {name: string; nodes: Element[]}).nodes.push(...tail);
    return groups;
  }

  /* vocabulary and grammar: one leaf per CEFR band, in order */
  const levelBox = flow.querySelector(':scope > .domains');
  if (levelBox && !(levelBox as HTMLElement).hidden) {
    const all = [...levelBox.children]
      .filter((el) => el.matches('.vgroup, .glevel'));
    const bands = all
      /* a band the search emptied is not a leaf you should be able to
         turn to; it reads as a blank page */
      .filter((band) => !(band as HTMLElement).hidden
        && [...band.querySelectorAll('.vbtn, .gbtn')].some((b) => !(b as HTMLElement).hidden));
    if (bands.length) {
      const parts = bands.map((band) => ({
        name: levelName(band) || 'Contents',
        nodes: [band],
      }));
      kids.forEach((el) => {
        if (el !== levelBox) (parts[parts.length - 1] as {name: string; nodes: Element[]}).nodes.push(el);
      });
      return parts;
    }
    if (all.length) return [{name: 'No matches', nodes: kids}];
  }

  /* reading strategies: one shelf page; a long shelf scrolls */
  if (flow.querySelector(':scope > .rdlist')) {
    return [{name: 'Strategies', nodes: kids}];
  }

  /* library lessons: a dozen per page, so a book of forty is four leaves
     and not forty */
  const grid = flow.querySelector(':scope > .bgrid');
  if (grid) {
    const lessons = [...grid.children];
    const lead = kids.filter((el) => el !== grid);
    const step = 12;
    const parts: {name: string; nodes: Element[]}[] = [];
    for (let i = 0; i < lessons.length; i += step) {
      const slice = lessons.slice(i, i + step);
      parts.push({
        name: 'Lessons ' + (i + 1) + '–' +
          Math.min(lessons.length, i + step),
        nodes: slice,
      });
    }
    if (!parts.length) parts.push({name: 'Lessons', nodes: lead});
    else (parts[0] as {name: string; nodes: Element[]}).nodes.unshift(...lead);
    return parts;
  }

  /* a story or a strategy: its own sections, one kind of work per page */
  if (flow.querySelector(':scope > .rdsec')) {
    const sections = kids.filter((el) => el.classList.contains('rdsec'));
    /* a grammar page names its own parts: lesson, drill, result */
    const grammarView = !!flow.closest('#gbody');
    const lead = kids.filter((el) => !el.classList.contains('rdsec')
      && !el.matches('.rdresult, .rdfoot, .stnext'));
    const tail = kids.filter((el) => el.matches('.rdresult, .rdfoot, .stnext'));
    sections.forEach((sec) => {
      const low = labelOf(sec).toLowerCase();
      let name = '';
      if (grammarView) {
        const exact: Record<string, string> = {
          'how it works': 'How it works',
          'when to use it': 'When to use it',
        };
        name = exact[low] || title(low);
      }
      else if (low === 'the story') name = 'The story';
      else if (low === 'important words') name = 'Words';
      else if (low === 'useful expressions') name = 'Expressions';
      else if (low === 'grammar in the story') name = 'Grammar';
      else if (low === 'what it is' || low === 'why it works'
        || low === 'when to use it' || low === 'how it works') {
        name = 'The strategy';
      } else if (low === 'worked example' || low === 'common mistakes'
        || low === 'practical tips' || low === 'checklist') {
        name = 'Example & tips';
      } else if (low === 'practice reading') name = 'Passage';
      else if (low === 'a model answer') name = '__merge';
      else if ((sec.querySelector('.rdqhead b') || {}).textContent) {
        name = pretty((sec.querySelector('.rdqhead b') as HTMLElement).textContent);
      } else name = low ? title(low) : '__merge';
      if (name === '__merge') {
        if (out.length) (out[out.length - 1] as {name: string; nodes: Element[]}).nodes.push(sec);
        else out.push({name: 'More', nodes: [sec]});
      } else add(name, sec);
    });
    if (!out.length) return [{name: 'Contents', nodes: kids}];
    (out[0] as {name: string; nodes: Element[]}).nodes.unshift(...lead);
    (out[out.length - 1] as {name: string; nodes: Element[]}).nodes.push(...tail);
    return out;
  }

  /* the library shelf: its three books on one leaf */
  if (flow.querySelector(':scope > .bbook')) {
    return [{name: 'Library', nodes: kids}];
  }

  /* one lesson's words */
  if (flow.querySelector('.bwords, .bstick')) {
    return [{name: 'Words', nodes: kids}];
  }

  /* anything else: one page, scrolling if it must */
  const empty = flow.querySelector('.pempty:not([hidden])');
  return [{name: empty ? 'No matches' : 'Contents', nodes: kids}];
}

const OPTS: Record<string, {pin: string}> = {
  stbody: {pin: '.stbar, .sttools, .stsearchrow, .stlevels'},
  rdbody: {pin: '.rdbar'},
  bbooks: {pin: '.bstick, .bback, .bhead2, .bmeta'},
  phstage: {pin: ''},
  vbody: {pin: '.vbar'},
  // gbody is deliberately absent: Grammar is a React root there (the
  // TypeScript app), and this frame adopts a host's children into its own
  // page and moves them back out on a re-render. Moving a React root's
  // children makes every later render fail to remove the nodes it placed
  // there, so the shelf empties and the panel goes blank. Vocabulary's
  // root sits one level deeper (#vbody > #vapp, with #vbody's own children
  // static), which is why it coexists; Grammar's root is #gbody itself.
};
const books = new Map<string, {host: HTMLElement; ensure: () => void; stop: () => void; go: (n: number) => void; refresh: () => void}>();
let guardTimer = 0;

function attach(host: HTMLElement | null, optsIn?: {pin: string}): {host: HTMLElement; ensure: () => void; stop: () => void; go: (n: number) => void; refresh: () => void} | null {
  const opts = optsIn || {pin: ''};
  if (!host || kidsOn()) return null;
  const hostEl = host as HTMLElement;
  const known = books.get(hostEl.id);
  if (known && known.host === hostEl) return known;
  if (known) known.stop();
  hostEl.classList.add('bk-host');
  const panel = hostEl.closest('[id$="panel"]') as HTMLElement | null;
  if (panel) panel.classList.add('bk-on');

  const shell = document.createElement('div');
  shell.className = 'bkshell';
  const pins = document.createElement('div');
  pins.className = 'bkpins';
  pins.hidden = true;
  const view = document.createElement('div');
  view.className = 'bkview';
  view.setAttribute('role', 'region');
  view.setAttribute('aria-label', 'Page');
  const page = document.createElement('div');
  page.className = 'bkpage';
  const flow = document.createElement('div');
  flow.className = 'bkflow';
  page.appendChild(flow);
  view.appendChild(page);

  const bar = document.createElement('div');
  bar.className = 'bkbar';
  const mk = (ch: string, label: string) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'bkbtn';
    b.textContent = ch;
    b.setAttribute('aria-label', label);
    return b;
  };
  const prev = mk('\u2039', 'Previous page');
  const next = mk('\u203a', 'Next page');
  const meter = document.createElement('div');
  meter.className = 'bkmeter';
  const top = document.createElement('div');
  top.className = 'bktop';
  const name = document.createElement('span');
  name.className = 'bklabel';
  const count = document.createElement('span');
  count.className = 'bkcount';
  count.setAttribute('aria-live', 'polite');
  top.append(name, count);
  const track = document.createElement('span');
  track.className = 'bkprogress';
  const fill = document.createElement('i');
  track.appendChild(fill);
  meter.append(top, track);
  bar.append(prev, meter, next);
  shell.append(pins, view, bar);

  let chapters: {name: string; nodes: Element[]}[] = [], at = 0, shown = -1, flip = false, queued = false,
      resetQ = false, lastKids: Element[] = [], containers: HTMLElement[] = [];

  function adopt() {
    if (shell.parentNode !== hostEl) {
      /* a full re-render of the section wipes the frame; put the same
         frame back and bring the fresh content into its page */
      const stray = [...hostEl.childNodes].filter((n) => n !== shell);
      flow.replaceChildren();
      pins.replaceChildren();
      pins.hidden = true;
      hostEl.appendChild(shell);
      stray.forEach((n) => flow.appendChild(n));
    } else {
      [...hostEl.childNodes].forEach((n) => {
        if (n !== shell) flow.appendChild(n);
      });
    }
  }

  function pin() {
    if (!opts.pin) return;
    [...flow.children].forEach((el) => {
      if (el.matches(opts.pin)) pins.appendChild(el);
    });
    pins.hidden = !pins.children.length;
  }

  function rebuild() {
    page.classList.remove('bk-out-next', 'bk-out-prev',
      'bk-in-next', 'bk-in-prev');

    const kids = [...flow.children];
    /* a new view (another story, a sound topic) replaces its nodes and
       starts on page one; feedback merely added to the page must not
       throw the reader back to the start */
    const replaced = lastKids.some((k) => !kids.includes(k));
    lastKids = kids;

    const keep = chapters[at] ? (chapters[at] as {name: string}).name : '';
    /* Whatever page is showing may itself be a wrapper: the grammar shelf's
       level box is one page while the shelf is open and the parent of six
       pages once a lesson has been opened and closed, so the 'bk-away' that
       the last paint put on it outlives the chapter that put it there. The
       shelf then paints its band as visible inside a parent nobody unhid,
       and the page is blank. Clear the last paint before reading the new
       chapters; paint() below applies it again from scratch. */
    chapters.forEach((c) => c.nodes.forEach((n) => n.classList.remove('bk-away')));
    chapters = chaptersOf(flow);
    containers = [];
    chapters.forEach((c) => c.nodes.forEach((n) => {
      const par = n.parentElement;
      if (par && par !== flow && !containers.includes(par)) containers.push(par);
    }));

    const found = chapters.findIndex((c) => c.name === keep);
    at = (replaced || found < 0) ? 0 : found;
    if (at >= chapters.length) at = 0;
    paint(replaced);
  }

  /* The reader's place belongs to the reader: only a new chapter or a new
     view starts at the top. A re-render, a resize or a live update must
     leave the current scroll position alone. */
  function paint(reset?: boolean) {
    chapters.forEach((c, i) => c.nodes.forEach((n) => {
      n.classList.toggle('bk-away', i !== at);
    }));
    containers.forEach((p) => {
      p.hidden = ![...p.children].some(
        (c) => !c.classList.contains('bk-away') && !(c as HTMLElement).hidden);
    });
    const c = chapters[at] || {name: ''};
    name.textContent = c.name;
    count.textContent = (at + 1) + ' / ' + chapters.length;
    fill.style.width = ((at + 1) * 100 / Math.max(1, chapters.length)) + '%';
    prev.disabled = at === 0;
    next.disabled = at === chapters.length - 1;
    view.setAttribute('aria-label',
      c.name + ' - page ' + (at + 1) + ' of ' + chapters.length);
    if (reset || at !== shown) {
      view.scrollTop = 0;
      shown = at;
    }
  }

  function go(step: number) {
    const to = at + step;
    if (flip || to < 0 || to >= chapters.length) return;
    const turn = () => { at = to; paint(); };
    if (reduced()) { turn(); return; }
    flip = true;
    page.classList.remove('bk-out-next', 'bk-out-prev',
      'bk-in-next', 'bk-in-prev');
    page.classList.add(step > 0 ? 'bk-out-next' : 'bk-out-prev');
    window.setTimeout(() => {
      turn();
      page.classList.remove('bk-out-next', 'bk-out-prev');
      page.classList.add(step > 0 ? 'bk-in-next' : 'bk-in-prev');
      window.setTimeout(() => {
        page.classList.remove('bk-in-next', 'bk-in-prev');
        flip = false;
      }, 360);
    }, 150);
  }

  function queue(reset: boolean) {
    resetQ = resetQ || reset;
    if (queued) return;
    queued = true;
    window.setTimeout(() => {
      queued = false;
      const r = resetQ;
      resetQ = false;
      adopt();
      pin();
      if (r) lastKids = [];
      rebuild();
    }, 16);
  }

  prev.onclick = () => go(-1);
  next.onclick = () => go(1);
  hostEl.addEventListener('keydown', (e: KeyboardEvent) => {
    if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return;
    const t = e.target as HTMLElement | null;
    if (t && t.closest && t.closest(
      'input, textarea, select, .pn, [contenteditable="true"]')) return;
    if (e.key === 'ArrowRight' || e.key === 'PageDown') {
      e.preventDefault(); go(1);
    } else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {
      e.preventDefault(); go(-1);
    }
  });

  adopt();
  pin();
  const mo = new MutationObserver(() => queue(false));
  mo.observe(hostEl, {childList: true, subtree: true});
  let panelMo: MutationObserver | null = null, onInput: (() => void) | null = null;
  if (panel) {
    panelMo = new MutationObserver(() => queue(false));
    panelMo.observe(panel, {attributes: true, attributeFilter: ['class']});
    /* Typing narrows the shelf. The panel's own filter has already run by
       the time this bubbles up, so rebuild now: the leaves are only the
       bands that still hold a result. */
    onInput = () => { lastKids = []; rebuild(); };
    panel.addEventListener('input', onInput);
  }
  let ro: ResizeObserver | null = null;
  if (window.ResizeObserver) {
    ro = new ResizeObserver(() => queue(false));
    ro.observe(view);
  }
  queue(true);
  const api = {
    host: hostEl,
    ensure: () => {
      if (shell.parentNode !== hostEl) queue(true);
    },
    stop: () => {
      mo.disconnect();
      if (panelMo) panelMo.disconnect();
      if (ro) ro.disconnect();
      if (panel && onInput) panel.removeEventListener('input', onInput);
    },
    go: (n: number) => { at = Math.min(Math.max(0, n), chapters.length - 1); paint(); },
    refresh: () => queue(true),
  };
  books.set(hostEl.id, api);
  return api;
}

/* The app may rebuild a section from scratch, replacing the element we
   hold. Follow the live element and re-frame it when that happens. */
function guard() {
  if (kidsOn()) return;
  Object.keys(OPTS).forEach((id) => {
    const host = document.getElementById(id);
    if (!host) return;
    const cur = books.get(id);
    if (!cur || cur.host !== host) attach(host, OPTS[id]);
    else cur.ensure();
  });
}
let watching = false;
function watch() {
  if (watching) return;
  watching = true;
  new MutationObserver(() => {
    if (guardTimer) return;
    guardTimer = window.setTimeout(() => {
      guardTimer = 0;
      guard();
    }, 90);
  }).observe(document.body, {childList: true, subtree: true});
}

function boot() {
  if (kidsOn()) return;
  Object.keys(OPTS).forEach((id) => {
    attach(document.getElementById(id), OPTS[id]);
  });
  watch();
}

  return { attach, boot, of: (id: string) => books.get(id) || null };
}
