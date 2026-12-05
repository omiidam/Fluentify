/* ---- the bookmark control ---------------------------------------------
 * One small button, on every word card in the vocabulary section, that saves
 * that word to the review deck - or takes it back out.
 *
 * It is a factory rather than a React root on purpose. The vocabulary shelf
 * draws up to twenty cards per page and re-draws them on every search, and a
 * React root per card would be twenty reconcilers for twenty 26px buttons.
 * The deck is still the single owner of what is saved; this file only paints
 * the state the deck reports and asks it to change.
 *
 * Every card gets its state from the deck, so a word removed in the Review
 * panel loses its filled bookmark on the shelf the moment the deck says so -
 * there is no second copy of "saved" anywhere.
 */
import { identityOf, type ReviewDeck } from './deck';
import { reviewIcon } from './icons';
import type { WordEntry } from './types';

/** Fired by the mount whenever the deck changes, for the page's own UI. */
export const REVIEW_CHANGED = 'fluentify:review-changed';

const SAVED_LABEL = 'In review — در مرور';
const SAVE_LABEL = 'Save to review — ذخیره برای مرور';

export interface ReviewButton extends HTMLButtonElement {
  /** Repaint from the deck; called on click, on the deck's event, and by the
   *  page when it re-uses a card instead of rebuilding it. */
  sync(): void;
}

export function createReviewButton(deck: ReviewDeck, entry: WordEntry): ReviewButton {
  const el = document.createElement('button') as ReviewButton;
  el.type = 'button';
  el.className = 'rvb';
  el.dataset.rvb = identityOf(entry);
  /* A second press within this window is the same press: a double-tap on a
     touch screen fires click twice, and toggling twice would leave the card
     exactly as the learner found it while looking saved. */
  let settled = 0;

  const paint = (): void => {
    const on = deck.has(entry);
    el.classList.toggle('on', on);
    el.setAttribute('aria-pressed', on ? 'true' : 'false');
    el.title = on ? SAVED_LABEL : SAVE_LABEL;
    el.setAttribute('aria-label', on ? SAVED_LABEL : SAVE_LABEL);
    el.innerHTML = reviewIcon(on ? 'bookmarkOn' : 'bookmark');
  };

  el.sync = paint;
  el.addEventListener('click', (ev) => {
    ev.stopPropagation();
    const now = Date.now();
    if (now - settled < 300) return;
    settled = now;
    deck.toggle(entry);
    paint();
  });

  /* The next card in the same list must not inherit this one's listener, and
   * the deck's listeners are not a place to leave twenty dead buttons: the
   * button detaches itself the first time it is asked to repaint after the
   * page has thrown it away. */
  const onDeckChange = (): void => {
    if (!el.isConnected) {
      window.removeEventListener(REVIEW_CHANGED, onDeckChange);
      return;
    }
    paint();
  };
  window.addEventListener(REVIEW_CHANGED, onDeckChange, { passive: true });

  paint();
  return el;
}
