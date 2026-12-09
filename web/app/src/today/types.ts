/* ---- what a day's English is, as daily.json writes it ------------------
 * The catalog is three lists: a word, an expression and a conversation, and
 * one item of each is offered per day. Every field is optional because the
 * panel has to draw an item that an older catalog wrote without one, and the
 * "missing from the catalog" card is a state the panel shows on purpose.
 */

export type Kind = 'words' | 'expressions' | 'conversations';

/** An English line and its Persian, each in its own script run. */
export interface Line {
  en?: string;
  fa?: string;
}

export interface Example {
  en?: string;
  fa?: string;
}

export interface Turn {
  who?: string;
  en?: string;
  fa?: string;
}

export interface Entry {
  id?: string;
  en?: string;
  fa?: string;
  ipa?: string;
  pos?: string;
  pos_fa?: string;
  level?: string;
  register?: string;
  def?: Line;
  use?: Line;
  when?: Line;
  alt?: Line;
  examples?: Example[];
  syn?: string[];
  ant?: string[];
  topic?: Line;
  setting?: Line;
  turns?: Turn[];
  key?: Line[];
  notes?: Line[];
}

export type Catalog = Partial<Record<Kind, Entry[]>>;

/** The completion record: a date and the ids met on it. */
export interface DayState {
  days: Record<string, string[]>;
}

/** Whether the day is offered at all, and whether today was turned down. */
export interface CardPrefs {
  hidden: boolean;
  skipped: Record<string, boolean>;
  finished: Record<string, boolean>;
}

/** The page's own record store, reached through the ports. */
export interface Store {
  read(): DayState;
  write(state: DayState): void;
  isDone(state: DayState, date: string, id: string): boolean;
  count(state: DayState, date: string, ids: string[]): number;
  readCard(): CardPrefs;
  writeCard(prefs: CardPrefs): CardPrefs;
}
