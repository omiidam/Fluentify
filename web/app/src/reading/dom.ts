/* ---- the small DOM helpers the reading panels share ---------------------
 * h(), fa(), faP() and ripple() were copied into each Python-owned module
 * (Reading, Stories) because the page had no shared helper. They are one
 * file now; the behaviour is the old behaviour, word for word.
 */

export type DomChild = Node | string | number | null | undefined | false | DomChild[];

export function h(
  tag: string,
  props: Record<string, unknown> | null,
  ...kids: DomChild[]
): HTMLElement {
  const node = document.createElement(tag);
  Object.entries(props || {}).forEach(([k, v]) => {
    if (v === null || v === undefined || v === false) return;
    if (k === 'class') node.className = v as string;
    else if (k === 'html') node.innerHTML = v as string;
    else if (k.startsWith('on')) node.addEventListener(k.slice(2), v as EventListener);
    else node.setAttribute(k, v === true ? '' : (v as string));
  });
  kids.flat().forEach((kid) => {
    if (kid === null || kid === undefined || kid === false) return;
    node.append(kid && (kid as Node).nodeType ? (kid as Node) : document.createTextNode(String(kid)));
  });
  return node;
}

/* Persian always in its own isolated run, never bare inside an English line */
export function fa(text: string, cls?: string): HTMLElement {
  return h('span', { class: (cls || '') + ' fa', dir: 'rtl', lang: 'fa' }, text);
}

export function faP(text: string, cls?: string): HTMLElement {
  return h('p', { class: (cls || '') + ' fa', dir: 'rtl', lang: 'fa' }, text);
}

/* One press, one ring from where the finger landed; skipped when the system
   asks for less motion. The reader opens a beat later so it is seen. */
export function ripple(el: HTMLElement, ev?: MouseEvent | KeyboardEvent): boolean {
  if (window.matchMedia
      && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return false;
  const box = el.getBoundingClientRect();
  const size = Math.max(box.width, box.height) * 2;
  const cx = ev && 'clientX' in ev && Number.isFinite(ev.clientX) ? ev.clientX : box.left + box.width / 2;
  const cy = ev && 'clientY' in ev && Number.isFinite(ev.clientY) ? ev.clientY : box.top + box.height / 2;
  const dot = h('span', { class: 'stripple', 'aria-hidden': 'true' });
  dot.style.width = dot.style.height = size + 'px';
  dot.style.left = (cx - box.left) + 'px';
  dot.style.top = (cy - box.top) + 'px';
  el.append(dot);
  window.setTimeout(() => dot.remove(), 620);
  return true;
}

/* The wait both shelves draw while their file arrives: a book whose page
   turns in three dimensions, a spinner and four shimmering slabs. */
export function skeleton(textEn: string, textFa: string): HTMLElement {
  const box = h('div', { class: 'stload', role: 'status', 'aria-live': 'polite' });
  box.append(h('div', { class: 'stflip', 'aria-hidden': 'true' },
    h('i', { class: 'leaf l1' }),
    h('i', { class: 'leaf l2' }),
    h('b', { class: 'spine' })));
  box.append(h('p', { class: 'stloadtxt' },
    h('span', { class: 'stspin', 'aria-hidden': 'true' }),
    h('span', {}, textEn + '… '),
    fa(textFa)));
  const shelf = h('div', { class: 'stshelf', 'aria-hidden': 'true' });
  for (let i = 0; i < 4; i += 1) {
    shelf.append(h('div', { class: 'stbone' },
      h('i', { class: 'dot' }),
      h('div', { class: 'lines' },
        h('i', { class: 'l-a' }),
        h('i', { class: 'l-b' }),
        h('i', { class: 'l-c' }))));
  }
  box.append(shelf);
  return box;
}
