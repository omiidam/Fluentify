/* ---- mounting the Today panel into the page ---------------------------
 * One root, one owner. #dapp is handed to React and the whole section - the
 * heading, the strip of three numbers, the date and the bar, the three cards,
 * the footnote and the switch - is one tree over the store that owns the day.
 * The page keeps no copy of this markup, so there is no second place for the
 * panel to drift to.
 */
import { createRoot } from 'react-dom/client';
import { Today } from './Today';
import { mount, refresh, snapshotOf, toggleDone, type TodayDay } from './store';
import { hasTodayPorts } from './ports';

export interface TodayApi {
  /** One paint. `force` ignores the "the date has not moved" shortcut. */
  refresh(force?: boolean): void;
  /** A tick from anywhere else in the page, by content id. */
  toggleDone(id: string): boolean;
  /** Today, for the Home dashboard: the same items and the same ticks. */
  snapshot(): Promise<TodayDay | null>;
}

export function mountToday(doc: Document, win: Window): TodayApi | null {
  const host = doc.getElementById('dapp');
  if (!host || !hasTodayPorts()) return null;
  const root = createRoot(host);
  root.render(<Today />);
  mount();
  void win;
  return {
    refresh(force = false) {
      void refresh(force);
    },
    toggleDone(id: string) {
      return toggleDone(id);
    },
    snapshot() {
      return snapshotOf();
    },
  };
}
