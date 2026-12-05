/* ---- mounting the vocabulary panel into the page ----------------------
 * One root, one owner. #vapp is emptied and React is handed the whole panel:
 * the Discover pages, the reader pages and the four tabs are one tree over one
 * store, so a repaint can never leave two pages describing different words.
 *
 * The panel's header controls live outside the root - Panels.init() moves them
 * into the header row - so they are kept as mount points: the search box
 * filters whatever page is showing, and the back control is the page's own way
 * out. Both are driven from the store, not from a second copy of the route.
 */
import { createRoot, type Root } from 'react-dom/client';
import { Discover } from './Discover';
import { book, type Snap } from './store';


export interface VocabApi {
  mount(): void;
  /** The page has new data (a level check, a new day): repaint counts. */
  refresh(): void;
  /** The header search; true when this panel consumed the keystrokes. */
  onSearch(value: string): boolean;
  /** A word by name, from the chat card or the mistake bank. */
  openNamed(word: string): boolean;
  /** The shelf's placeholder text, kept for the page's own calls. */
  shelfPlaceholder(text: string): void;
}

function backFor(snap: Snap): { label: string; run: () => void } | null {
  const route = snap.route;
  if (snap.view !== 'discover') return null;
  if (route.kind === 'home') return null;
  if (route.kind === 'all' || route.kind === 'collection') {
    return { label: 'Contents', run: () => book.setRoute({ kind: 'home' }) };
  }
  if (route.kind === 'lesson') {
    const from = route.from;
    const label = from.kind === 'collection'
      ? (book.collection(from.id)?.en ?? 'Contents')
      : (from.kind === 'all' ? 'All domains' : 'Contents');
    return { label, run: () => book.setRoute(from) };
  }
  if (route.kind === 'words') {
    return { label: route.dom.title_en, run: () => book.setRoute(route.from) };
  }
  if (route.kind === 'word') {
    return { label: route.dom.title_en, run: () => book.setRoute({ kind: 'words', dom: route.dom, from: route.from }) };
  }
  return { label: route.pair[0], run: () => book.setRoute({ kind: 'word', dom: route.dom, pair: route.pair, from: route.from }) };
}

export function mountVocab(doc: Document, win: Window): VocabApi {
  const host = doc.getElementById('vapp');
  if (!host) throw new Error('AdultsUI: #vapp is missing from the page');
  const chrome = doc.getElementById('vchrome');
  const search = doc.getElementById('vsearch') as HTMLInputElement | null;
  let root: Root | null = null;

  const sync = (snap: Snap) => {
    const back = backFor(snap);
    if (chrome) {
      chrome.hidden = back === null;
      chrome.title = back ? `Back to ${back.label}` : 'Back';
      chrome.setAttribute('aria-label', back ? `Back to ${back.label}` : 'Back');
      chrome.onclick = back ? (event) => {
        event.preventDefault();
        back.run();
      } : null;
    }
    if (search) {
      const onDiscover = snap.view === 'discover';
      const wordPage = snap.route.kind === 'word' || snap.route.kind === 'examples';
      const shows = onDiscover && !wordPage;
      search.hidden = !shows;
      if (shows) {
        search.setAttribute('aria-label', snap.route.kind === 'words'
          ? `Search ${(snap.route.dom.words ?? []).length} words`
          : 'Search domains');
      }
    }
  };

  const api: VocabApi = {
    mount() {
      book.mount();
      if (!root) {
        root = createRoot(host);
        root.render(<Discover />);
      }
      sync(book.snapshot());
      /* The header controls follow the route, so they re-sync on every change.
         The subscription lives as long as the page: one panel, one listener. */
      book.subscribe(() => sync(book.snapshot()));
      if (search) search.value = book.snapshot().search;
    },
    refresh() {
      book.refresh();
    },
    onSearch(value: string) {
      const used = book.onSearch(value);
      if (used) sync(book.snapshot());
      return used;
    },
    openNamed(word: string) {
      return book.openNamed(word);
    },
    shelfPlaceholder(_text: string) {
      /* the shelf is Discover now; its search field has one placeholder */
    },
  };
  void win;
  return api;
}
