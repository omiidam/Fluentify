/* ---- the Adults interface, in TypeScript ------------------------------
 * Entry point of web/app, bundled by tools/build_app.py into web/app/adults.js
 * and inlined by the page at the /*__ADULTS_UI__*\/ marker. It runs after the
 * body and after the page's own modules, which is why the bridge to the
 * ledger and the speech engine can be resolved at mount time.
 *
 * Sections move here one at a time, each owning its panel outright. Review is
 * first; the rest are still the page's until they move, and no route is drawn
 * by both.
 */
import { mountReview } from './review/mount';

export const VERSION = '1.0.0';

const review = mountReview(document, window);

window.AdultsUI = { review, version: VERSION };
