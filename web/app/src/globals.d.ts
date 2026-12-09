/* ---- the Adults page's globals, as the TypeScript app sees them --------
 * The page is mid-migration: this module owns the Review panel, while the
 * chat, the ledger and the speech engine are still the page's own modules.
 * They are reached through these declarations and nothing else, so the day
 * each one moves they become imports and the compiler says what changed.
 */
import type { MasteryState } from './review/types';
import type { VocabPorts } from './vocab/ports';
import type { TodayPorts } from './today/ports';

export interface SpeechApi {
  speak(text: string): void;
  stop(): void;
}

export interface MasteryApi {
  keyOf(date: Date): string;
  itemKey(kind: string, id: string): string;
  read(): MasteryState;
  write(state: MasteryState): void;
  seed(state: MasteryState, seeds: never[] | unknown[], today: string): MasteryState;
  grade(state: MasteryState, key: string, verdict: number, today: string): MasteryState;
  due(state: MasteryState, today: string): import('./review/types').MasteryItem[];
}

declare global {
  interface Window {
    Speech?: SpeechApi;
    Mastery?: MasteryApi;
    /** Handed over by the page just before the bundle runs. */
    FluentifyPorts?: {
      mastery?: MasteryApi;
      speech?: SpeechApi;
      vocab?: VocabPorts;
      today?: TodayPorts;
    };
    AdultsUI?: {
      review: {
        open(): void;
        refresh(): void;
        button(entry: import('./review/types').WordEntry): HTMLButtonElement;
      };
      vocab?: {
        mount(): void;
        refresh(): void;
        onSearch(value: string): boolean;
        openNamed(word: string): boolean;
        shelfPlaceholder(text: string): void;
      };
      today?: {
        refresh(force?: boolean): void;
        toggleDone(id: string): boolean;
        snapshot(): Promise<import('./today/store').TodayDay | null>;
      };
      version: string;
    };
    /** The page's bridge to the review deck, kept for the word cards and the
     *  chat that still call it. Everything here reaches the one deck. */
    Review?: {
      readonly items: readonly import('./review/types').ReviewItem[];
      has(word: string | import('./review/types').WordEntry): boolean;
      add(entry: import('./review/types').WordEntry): boolean;
      remove(word: string | import('./review/types').WordEntry): void;
      toggle(entry: import('./review/types').WordEntry): boolean;
      grade(entry: string | import('./review/types').WordEntry,
            verdict: import('./review/types').Verdict): void;
      button(entry: import('./review/types').WordEntry): HTMLButtonElement;
      reset(): void;
      clear(): void;
      refresh(): void;
      load(): void;
    };
  }
}

export {};
