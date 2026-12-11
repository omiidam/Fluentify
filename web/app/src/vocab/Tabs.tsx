/* The page that is not a place in the word bank: the evidence behind the
 * eight states.
 *
 * The read-only ledger stays the one source for the panel inside
 * Vocabulary. It still shows what was earned earlier: the words' states,
 * the retention after a week and a month, the review line, and the words
 * missed twice or more - recent correct and wrong pasts are kept.
 */
import { useMemo } from 'react';
import { book, useVocab } from './store';
import { VocabProgress } from './progress';
/* English keys, Persian labels: learn through your own language first. */
const STATE_FA: Record<string, string> = {
  new: '\u062f\u06cc\u062f\u0647\u0646\u0634\u062f\u0647',
  encountered: '\u062f\u06cc\u062f\u0647\u0634\u062f\u0647',
  recognized: '\u062a\u0634\u062e\u06cc\u0635\u062f\u0627\u062f\u0647',
  recalled: '\u0628\u0647\u06cc\u0627\u062f\u0622\u0648\u0631\u062f\u0647',
  practiced: '\u062a\u0645\u0631\u06cc\u0646\u200c\u0634\u062f\u0647',
  productive: '\u0642\u0627\u0628\u0644\u200c\u0627\u0633\u062a\u0641\u0627\u062f\u0647',
  retained: '\u062d\u0641\u0638\u0634\u062f\u0647',
  mastered: '\u0645\u0633\u0644\u0637',
};
const KIND_FA: Record<string, string> = {
  recognize: '\u062a\u0634\u062e\u06cc\u0635', recall: '\u0628\u0647\u200c\u06cc\u0627\u062f\u0622\u0648\u0631\u062f\u0646',
  practice: '\u062a\u0645\u0631\u06cc\u0646', produce: '\u0627\u0633\u062a\u0641\u0627\u062f\u0647', review: '\u0645\u0631\u0648\u0631',
};

export function ProgressView() {
  const snap = useVocab();
  const progress = VocabProgress;
  const summary = useMemo(
    () => progress.summary(progress.read(), Object.keys(snap.use?.words ?? {})),
    [snap.use, snap.version],
  );
  const retention = book.retention();
  const master = book.masteryStats();
  const mistakes = useMemo(() => book.mistakes(), [snap.version]);
  if (!summary) return null;

  return (
    <div className="vlprog" dir="rtl" lang="fa">
      <div className="vlbigrow">
        <div className="vlstat">
          <b>{String(summary.met)}</b>
          <span>لغت دیده‌شده</span>
          <i>{`از ${summary.total} لغت`}</i>
        </div>
        <div className="vlstat">
          <b>{String(summary.byState.recognized + summary.byState.recalled)}</b>
          <span>فهمیده</span>
          <i>تشخیص یا به‌یادآورده</i>
        </div>
        <div className="vlstat">
          <b>{String(summary.active)}</b>
          <span>قابل استفاده</span>
          <i>تمرین‌کرده یا بهتر</i>
        </div>
        <div className="vlstat">
          <b>{`${summary.activeOfMet}%`}</b>
          <span>فعال / دیده‌شده</span>
          <i>فاصلهٔ مهم</i>
        </div>
      </div>

      <div className="vlbar">
        {progress.STATES.map((state) => (summary.byState[state] ? (
          <i
            key={state}
            className={`vlseg ${state}`}
            style={{ flex: summary.byState[state] }}
            title={`${summary.byState[state]} ${STATE_FA[state] ?? state}`}
          />
        ) : null))}
      </div>
      <div className="vllegend">
        {progress.STATES.map((state) => (
          <span className="vlleg" key={state}>
            <i className={`dot ${state}`} />
            <b>{String(summary.byState[state])}</b>
            {` ${STATE_FA[state] ?? state}`}
          </span>
        ))}
      </div>

      {retention ? (
        <div className="vlret">
          <b>ماندگاری در حافظه</b>
          <span>
            {retention.pct7 == null
              ? 'هنوز مروری بعد از یک هفته برنگشته'
              : `${retention.pct7}% بعد از ۷ روز به یاد آورده (${retention.at7.good}/${retention.at7.n})`}
          </span>
          <span>
            {retention.pct30 == null
              ? 'هنوز مروری بعد از یک ماه نیست'
              : `${retention.pct30}% بعد از ۳۰ روز (${retention.at30.good}/${retention.at30.n})`}
          </span>
        </div>
      ) : null}
      <p className="vlmeta">
        {`${master.due} لغت برای مرور امروز \u00b7 ${master.learning} در حال یادگیری \u00b7 `
          + `${master.mature} تثبیت‌شده (فاصلهٔ مرور ۲۱ روز یا بیشتر)`}
      </p>

      <div className="vlmistakes">
        <div className="rdlabel">بانک اشتباه‌ها</div>
        {mistakes.length ? mistakes.slice(0, 8).map((row) => (
          <button
            key={`${row.word}-${row.kind}`}
            type="button"
            className="vlmistake"
            onClick={() => book.openNamed(row.word)}
          >
            <b><bdi dir="ltr">{row.word}</bdi></b>
            <span className="vlmeta">{`${KIND_FA[row.kind] ?? row.kind} \u00b7 ${row.n}\u00d7 اشتباه`}</span>
          </button>
        )) : (
          <p className="vlmeta">
            هنوز اشتباه تکراری نیست. لغت بعد از دومین اشتباه اینجا می‌آید؛ یک پاسخ غلط روز بد است، نه ضعف.
          </p>
        )}
      </div>
    </div>
  );
}
