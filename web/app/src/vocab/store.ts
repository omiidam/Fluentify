/* The vocabulary panel's one store.
 *
 * The page used to keep this in two modules (Vocab for the shelf reader,
 * VocabLearn for the four tabs) with a shared `current`. There is one book
 * here: one route, one search term, one review run, and every screen is a
 * function of that state. Nothing is rendered by the page any more, and no
 * second copy of the domains is fetched.
 */
import { useSyncExternalStore } from 'react';
import { fold, isKids, ports, readUse, speak, todayKey } from './ports';
import type {
  Collection,
  Dialogue,
  Domain,
  MasteryStats,
  MistakeRow,
  Pair,
  Passage,
  Proof,
  Retention,
  UseDoc,
  UseEntry,
} from './types';

export type From =
  | { kind: 'home' }
  | { kind: 'all' }
  | { kind: 'collection'; id: string };

export type Route =
  | { kind: 'home' }
  | { kind: 'all' }
  | { kind: 'collection'; id: string }
  | { kind: 'lesson'; dom: Domain; from: From }
  | { kind: 'words'; dom: Domain; from: From }
  | { kind: 'word'; dom: Domain; pair: Pair; from: From }
  | { kind: 'examples'; dom: Domain; pair: Pair; from: From };

export type View = 'discover' | 'review' | 'practice' | 'progress';
export type ReviewStep = 'recognize' | 'recall' | 'produce';

export interface ReviewRun {
  word: string;
  step: ReviewStep;
}

export interface Snap {
  version: number;
  view: View;
  route: Route;
  search: string;
  domains: Domain[];
  domainsReady: boolean;
  use: UseDoc | null;
  useError: boolean;
  review: ReviewRun | null;
  band: string;
}

const VIEWS: View[] = ['discover', 'review', 'practice', 'progress'];
const VIEW_KEY = 'fluentify.vocab.view';
const BANDS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];

function readView(): View {
  try {
    const raw = localStorage.getItem(VIEW_KEY);
    return VIEWS.find((view) => view === raw) ?? 'discover';
  } catch {
    return 'discover';
  }
}

function levelBand(): string {
  try {
    const raw = localStorage.getItem('fluentify.level.v2.result');
    const result = raw ? (JSON.parse(raw) as { overall?: unknown }) : null;
    return typeof result?.overall === 'string' ? result.overall : 'A1';
  } catch {
    return 'A1';
  }
}

function dayIndex(): number {
  return Math.floor(Date.now() / 86400000);
}

export class VocabBook {
  private snap: Snap = {
    version: 0,
    view: readView(),
    route: { kind: 'home' },
    search: '',
    domains: [],
    domainsReady: false,
    use: null,
    useError: false,
    review: null,
    band: levelBand(),
  };

  private listeners = new Set<() => void>();
  private loading: Promise<void> | null = null;

  /* ---- subscribing -------------------------------------------------- */

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  snapshot = (): Snap => this.snap;

  private set(patch: Partial<Snap>): void {
    this.snap = { ...this.snap, ...patch, version: this.snap.version + 1 };
    for (const listener of this.listeners) listener();
  }

  /* ---- the knowledge behind the panel --------------------------------- */

  private ensureUse(): void {
    if (this.snap.use || this.snap.useError) return;
    readUse()
      .then((doc) => this.set({ use: doc }))
      .catch(() => this.set({ useError: true }));
  }

  /** The domains, read once, from the shelf's own endpoint. */
  mount(): void {
    this.ensureUse();
    if (this.snap.domainsReady || this.loading) return;
    this.loading = ports()
      .json<{ fa?: string; items?: Domain[] }[]>('vocabulary')
      .then((groups) => {
        const every: Domain[] = [];
        for (const group of groups ?? []) {
          for (const domain of group.items ?? []) {
            if (domain.id) every.push({ ...domain, group_fa: group.fa });
          }
        }
        this.set({ domains: every, domainsReady: true, band: levelBand() });
      })
      .catch(() => this.set({ domainsReady: true }))
      .finally(() => {
        this.loading = null;
      });
  }

  /** A repaint the page asks for: the day may have changed, the band too. */
  refresh(): void {
    this.set({ band: levelBand() });
    this.ensureUse();
  }

  entry(word: string): UseEntry | null {
    const key = String(word ?? '').trim().toLowerCase();
    return this.snap.use?.words[key] ?? null;
  }

  passage(id: string): Passage | null {
    return (this.snap.use?.wild ?? []).find((p) => p.id === id) ?? null;
  }

  dialogueFor(id: string): Dialogue | null {
    return this.snap.use?.dialogues?.[id] ?? null;
  }

  collection(id: string): Collection | null {
    return (this.snap.use?.collections ?? []).find((c) => c.id === id) ?? null;
  }

  /** The due words from the one ledger, in the panel's own shape. */
  dueWords(limit = 40): { word: string; en: string; fa: string }[] {
    const mastery = ports().mastery;
    if (!mastery) return [];
    const rows = mastery.due(mastery.read(), todayKey());
    const out: { word: string; en: string; fa: string }[] = [];
    for (const item of rows) {
      if (item.kind !== 'word') continue;
      const entry = this.entry(item.en || item.k);
      if (!entry) continue;
      out.push({ word: entry.w, en: entry.w, fa: entry.fa ?? item.fa ?? '' });
      if (out.length >= limit) break;
    }
    return out;
  }

  /** A word is met when its page opens: it enters the line and the ladder. */
  meet(word: string): void {
    const progress = ports().progress;
    if (!progress) return;
    const master = ports().mastery;
    const entry = this.entry(word);
    const today = todayKey();
    progress.write(progress.seen(progress.read(), word, today));
    if (master && entry) {
      master.write(master.seed(master.read(), [{
        key: master.itemKey('word', word.toLowerCase()),
        kind: 'word',
        en: word,
        fa: entry.fa ?? '',
        level: entry.level ?? '',
      }], today));
    }
  }

  /** The review's verdict, in both ledgers. */
  gradeReview(word: string, ok: boolean): void {
    const master = ports().mastery;
    const today = todayKey();
    if (master) {
      const key = master.itemKey('word', word.toLowerCase());
      master.write(master.grade(master.read(), key, ok ? 2 : 0, today));
    }
    this.proof(word, 'review', ok);
  }

  proof(word: string, kind: Proof, ok: boolean): void {
    const progress = ports().progress;
    if (!progress) return;
    const today = todayKey();
    const state = ok
      ? progress.hit(progress.read(), word, kind, today)
      : progress.miss(progress.read(), word, kind, today);
    progress.write(state);
    this.set({});
  }

  /** Every word a dialogue or a passage taught, credited at once. */
  markWords(words: string[], kind: Proof): void {
    const progress = ports().progress;
    if (!progress) return;
    const today = todayKey();
    let state = progress.read();
    for (const word of words) state = progress.hit(state, word, kind, today);
    progress.write(state);
    this.set({});
  }

  stateOfWord(word: string): string {
    const progress = ports().progress;
    if (!progress) return 'new';
    return progress.stateOf(progress.get(progress.read(), word));
  }

  /** The words at one band the learner has never opened, at most `limit`. */
  newWordsAt(band: string, limit: number): UseEntry[] {
    const progress = ports().progress;
    const words = this.snap.use?.words ?? {};
    const out: UseEntry[] = [];
    for (const word of Object.keys(words).sort()) {
      const entry = words[word];
      if (!entry || entry.level !== band) continue;
      if (progress && progress.stateOf(progress.get(progress.read(), word)) !== 'new') continue;
      out.push(entry);
    }
    if (!out.length) return out;
    const seed = dayIndex();
    const picks: UseEntry[] = [];
    for (let step = 0; picks.length < limit && step < out.length; step += 1) {
      const at = (seed * 13 + step * 29) % out.length;
      const pick = out[at];
      if (pick && !picks.includes(pick)) picks.push(pick);
    }
    return picks;
  }

  masteryStats(): MasteryStats {
    const master = ports().mastery;
    if (!master) return { total: 0, due: 0, learning: 0, mature: 0 };
    return master.stats(master.read(), todayKey());
  }

  retention(): Retention | null {
    const master = ports().mastery;
    return master ? master.retention(master.read()) : null;
  }

  mistakes(): MistakeRow[] {
    const progress = ports().progress;
    if (!progress) return [];
    return progress.mistakes(progress.read(), 2);
  }

  /* ---- the review run ------------------------------------------------- */

  startReview(word: string | null): void {
    this.set({ review: word ? { word, step: 'recognize' } : null });
  }

  stepReview(step: ReviewStep): void {
    const review = this.snap.review;
    if (!review) return;
    this.set({ review: { word: review.word, step } });
  }

  finishReview(): void {
    this.set({ review: null });
  }

  /* ---- moving around ------------------------------------------------- */

  setRoute(route: Route, view: View = 'discover'): void {
    this.set({ view, route, search: '' });
  }

  openCollection(id: string): void {
    this.set({
      view: 'discover',
      route: this.collection(id) ? { kind: 'collection', id } : { kind: 'home' },
      search: '',
    });
  }

  /** One way back: the page a route came from, never a minute copy of it. */
  from(route: Route): From {
    if (route.kind === 'collection') return { kind: 'collection', id: route.id };
    if (route.kind === 'all') return { kind: 'all' };
    if (route.kind === 'lesson' || route.kind === 'words'
      || route.kind === 'word' || route.kind === 'examples') return route.from;
    return { kind: 'home' };
  }

  openAll(): void {
    this.set({ view: 'discover', route: { kind: 'all' }, search: '' });
  }

  openDomain(dom: Domain, from: From): void {
    this.set({ view: 'discover', route: { kind: 'lesson', dom, from }, search: '' });
  }

  openWords(dom: Domain, from: From): void {
    this.set({ view: 'discover', route: { kind: 'words', dom, from }, search: '' });
  }

  openWord(dom: Domain, pair: Pair, from: From): void {
    this.meet(pair[0]);
    this.set({ view: 'discover', route: { kind: 'word', dom, pair, from }, search: '' });
  }

  /** A word by name, from the home page, the review or the mistake bank. */
  openNamed(word: string): boolean {
    const key = String(word ?? '').trim().toLowerCase();
    for (const dom of this.snap.domains) {
      const pair = (dom.words ?? []).find(
        (candidate) => String(candidate[0]).toLowerCase() === key,
      );
      if (pair) {
        this.openWord(dom, pair, { kind: 'home' });
        return true;
      }
    }
    return false;
  }

  openExamples(dom: Domain, pair: Pair, from: From): void {
    this.set({ view: 'discover', route: { kind: 'examples', dom, pair, from }, search: '' });
  }

  openTab(view: View): void {
    this.choose(view);
  }

  /** The four shortcuts always land on their own first page. */
  choose(view: View): void {
    try {
      localStorage.setItem(VIEW_KEY, view);
    } catch {
      /* a preference, not a fact: the tab still changes for this session */
    }
    this.set({ view, route: { kind: 'home' }, search: '', review: null });
  }

  /* ---- filtering ----------------------------------------------------- */

  /** The search box filters what is in front of the learner. */
  onSearch(value: string): boolean {
    const route = this.snap.route;
    if (route.kind === 'word' || route.kind === 'examples') return false;
    if (this.snap.view !== 'discover') return false;
    this.set({ search: value });
    return true;
  }

  filteredDomains(): Domain[] {
    const { domains, search } = this.snap;
    const terms = fold(search).split(' ').filter(Boolean);
    if (!terms.length) return domains;
    return domains.filter((dom) => {
      const hay = fold(`${dom.title_en} ${dom.title_fa ?? ''} ${dom.level ?? ''}`);
      return terms.every((term) => hay.includes(term));
    });
  }

  /** The domains by band, in the order the directory paints them. */
  bands(domains = this.filteredDomains()): { level: string; items: Domain[] }[] {
    const out: { level: string; items: Domain[] }[] = [];
    for (const level of BANDS) {
      const items = domains.filter((dom) => (dom.level ?? 'A1') === level);
      if (items.length) out.push({ level, items });
    }
    return out;
  }

  filteredWords(dom: Domain): Pair[] {
    const terms = fold(this.snap.search).split(' ').filter(Boolean);
    const words = dom.words ?? [];
    if (!terms.length) return words;
    return words.filter((pair) => {
      const hay = fold(`${pair[0]} ${pair[1] ?? ''}`);
      return terms.every((term) => hay.includes(term));
    });
  }

  speak = speak;
}

export const book = new VocabBook();

export function useVocab(): Snap {
  return useSyncExternalStore(book.subscribe, book.snapshot, book.snapshot);
}

export function adultsHere(): boolean {
  return !isKids();
}
