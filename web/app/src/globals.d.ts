/* ---- the Adults page's globals, as the TypeScript app sees them --------
 * The page is mid-migration: this module owns the Review panel, while the
 * chat, the ledger and the speech engine are still the page's own modules.
 * They are reached through these declarations and nothing else, so the day
 * each one moves they become imports and the compiler says what changed.
 */
import type { MasteryState } from './review/types';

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
    FluentifyPorts?: { mastery?: MasteryApi; speech?: SpeechApi };
    AdultsUI?: {
      review: {
        open(): void;
        refresh(): void;
      };
      version: string;
    };
  }
}

export {};
