/* ---- the review glyphs -------------------------------------------------
 * Five icons, drawn here rather than fetched: the page inlines this bundle
 * into a <script> with no module server, and the app already draws every
 * other icon it has as an inline path, so a package of 1,600 icons would be
 * a dependency bought for five of them.
 *
 * They are stroke drawings on `currentColor`, which is what lets the six
 * states (default, hover, focus, active, selected, disabled) be painted by
 * CSS alone - the icon has no colour of its own to fight the theme.
 */

export type ReviewGlyph =
  | 'bookmark'    // not saved
  | 'bookmarkOn'  // saved
  | 'again'       // rotate-ccw
  | 'hard'        // brain
  | 'good'        // check-circle
  | 'easy';       // zap

const PATHS: Record<ReviewGlyph, string> = {
  bookmark:
    '<path d="M7 4.4h10a1.6 1.6 0 0 1 1.6 1.6v13.6L12 15.9l-6.6 3.7V6a1.6 1.6 0 0 1 1.6-1.6Z"/>' +
    '<path d="M12 8.2v4.4M9.8 10.4h4.4"/>',
  bookmarkOn:
    '<path d="M7 4.4h10a1.6 1.6 0 0 1 1.6 1.6v13.6L12 15.9l-6.6 3.7V6a1.6 1.6 0 0 1 1.6-1.6Z"/>' +
    '<path d="m9.2 10.2 2 2 3.8-4"/>',
  again:
    '<path d="M3.6 3.6v5h5"/>' +
    '<path d="M3.9 12.8A8.3 8.3 0 1 0 6.2 6.1L3.6 8.6"/>',
  hard:
    '<path d="M12 6.1a2.7 2.7 0 0 0-5 1.2 2.9 2.9 0 0 0-1.1 5.4 2.9 2.9 0 0 0 2 4.6' +
    'A2.6 2.6 0 0 0 12 18.6"/>' +
    '<path d="M12 6.1a2.7 2.7 0 0 1 5 1.2 2.9 2.9 0 0 1 1.1 5.4 2.9 2.9 0 0 1-2 4.6' +
    'A2.6 2.6 0 0 1 12 18.6"/>' +
    '<path d="M12 6.1v12.5"/>',
  good:
    '<circle cx="12" cy="12" r="8.4"/>' +
    '<path d="m8.3 12.3 2.6 2.6 4.8-5.4"/>',
  easy:
    '<path d="M13.4 3.2 6 13.4h4.9L9.8 20.8l7.4-10.4h-4.9l1.1-7.2Z"/>',
};

/** One icon as markup. `cls` lands on the <svg> so a rule can size it. */
export function reviewIcon(glyph: ReviewGlyph, cls = ''): string {
  return (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"' +
    ' stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"' +
    (cls ? ` class="${cls}"` : '') +
    `>${PATHS[glyph]}</svg>`
  );
}
