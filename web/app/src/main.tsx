/* ---- the Adults interface, in TypeScript ------------------------------
 * Entry point of web/app, bundled by tools/build_app.py into web/app/adults.js
 * and inlined by the page at the /*__ADULTS_UI__*\/ marker. It runs after the
 * body and after the page's own modules, which is why the bridge to the
 * ledger, the dictionary and the speech engine can be resolved at mount time.
 *
 * Sections move here one at a time, each owning its panel outright. Review and
 * Vocabulary are the two that have moved; the rest are still the page's until
 * they move, and no route is drawn by both.
 */
import { mountReview } from './review/mount';
import { mountVocab } from './vocab/mount';
import { setVocabPorts } from './vocab/ports';
import { mountToday } from './today/mount';
import { setTodayPorts } from './today/ports';

export const VERSION = '1.1.0';

const review = mountReview(document, window);

/* The panel is the page's until its port is handed over. Without it the
   bundle still runs the review deck, and the vocabulary tile opens the panel
   the old code left behind (nothing) rather than a page with no data. */
const handed = window.FluentifyPorts?.vocab;
if (handed) setVocabPorts(handed);
const vocab = handed ? mountVocab(document, window) : null;

/* Today's English owns its panel outright: the catalog, the record and the
   calendar are the page's, and they arrive through one typed port. */
const todayPorts = window.FluentifyPorts?.today;
if (todayPorts) setTodayPorts(todayPorts);
const today = todayPorts ? mountToday(document, window) : null;

window.AdultsUI = { review, vocab: vocab ?? undefined, today: today ?? undefined, version: VERSION };
