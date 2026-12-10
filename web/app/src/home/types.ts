/* ---- what the Home dashboard reads, as the page writes it ----------------
 * Home owns no record of its own except the goal, so everything it paints
 * arrives through these doors: the daily ticks, the path summary, the
 * pronunciation shelf, the grammar shelf, the stories, the weekly review and
 * the panel switcher. Every door is a lazy wrapper in webapp.py, resolved at
 * call time, because the modules behind them mount in the same bundle.
 */
import type { StoryCatalogRow, StoryProgress } from '../reading/types';

export interface GrammarRow {
  id: string;
  level: string;
  title_en: string;
  minutes: number;
}

export interface PathLesson {
  id: string;
  level: string;
  levelLabel: string;
  skill: string;
  unit: string;
  title: string;
  at: number;
}

export interface PathResume {
  levelId: string;
  levelLabel: string;
  lessonId: string;
  title: string;
  unit: string;
  skill: string;
  done: number;
  total: number;
}

export interface PathSummary {
  lessons: PathLesson[];
  latest: PathLesson | null;
  bySkill: Record<string, number>;
  resume: PathResume | null;
  level: string;
}

export interface PronNext {
  id: string;
  title: string;
  level: string;
  minutes: number;
}

export interface PronProgress {
  seen: number;
  right?: number;
  accuracy: number | null;
  lessons?: number;
  total?: number;
  next: PronNext | null;
}

/** The slice of pronunciation progress Home reads; older shapes may omit fields. */
export interface PronLike {
  seen?: number;
  accuracy?: number | null;
  next?: PronNext | null;
}

export interface WeeklySummary {
  period?: string;
  items: number;
  words?: number;
  expressions?: number;
  minimum: number;
  enough: boolean;
  open: boolean;
  status: string;
  result: { right: number; total: number } | null;
}

export interface HomePorts {
  /** The daily ticks by date (DailyStore.read().days). */
  dailyDays(): Record<string, string[]>;
  /** True while a child is signed in: Home is not theirs. */
  isKids(): boolean;
  /** Open a panel by id, running its on-open hook first when one is given. */
  openPanel(id: string, hook?: (() => void) | null): void;
  /** The panel that is open, or null when Chat itself is showing. */
  panelsOpen(): string | null;
  /** A panel's on-open hook (PANEL_ON_OPEN), or null. */
  panelHook(id: string): (() => void) | null;
  /** Run this once when a panel closes. */
  onPanelClose(id: string, fn: () => void): void;
  /** Close whatever section is covering the transcript. */
  closeAllPanels(): void;
  /** The learning path's home summary, or null when there is no path. */
  pathSummary(): Promise<PathSummary | null>;
  /** Continue the course where the learner left it, or open the path panel. */
  pathResume(): void;
  /** Pronunciation progress; the empty shape when the studio is absent. */
  pronProgress(): PronProgress;
  /** Open one pronunciation lesson, or the studio panel. */
  pronOpen(id: string): void;
  /** The grammar shelf rows. */
  grammarList(): GrammarRow[];
  /** Whether a grammar topic is already completed. */
  grammarDone(id: string): boolean;
  /** Open one grammar lesson by topic id. */
  grammarOpen(id: string): void;
  /** Read the grammar shelf if it has not been read. */
  loadGrammar(): Promise<void>;
  /** Read the stories catalog if it has not been read. */
  storiesLoad(): Promise<void>;
  storiesCatalog(): StoryCatalogRow[];
  storiesProgress(id: string): StoryProgress;
  /** Open one story; false when the stories module is absent. */
  storiesOpen(id: string): boolean;
  /** The listening shelf document, through the page's one cached JSON door.
   *  Home reads its `levels` list, exactly as loadJSON('listening') gave it. */
  listeningLevels(): Promise<{levels?: unknown[]} | null>;
  /** The weekly review's state, or null. */
  weeklySummary(): WeeklySummary | null;
  weeklyOpen(view: string): void;
  /** Resume (never restart) the level check. */
  startCheck(): void;
}
