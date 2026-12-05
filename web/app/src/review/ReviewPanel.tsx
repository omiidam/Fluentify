/* The review panel, as React components.
 *
 * The markup is the page's own: every element carries the class the stylesheet
 * already styles (.rtop, .rtab, .rcard, .rword, .racts, .rbtn, .rdots, .rrow,
 * .rlist), so the panel looks the same as before and the theme's variables
 * still colour it. What changed is who builds it - React, with keys and no
 * innerHTML - and that the Due tab now exists: the old paint() called
 * this.paintDue(), which had never been written, so the tab threw. It is a
 * real list here, over the same ledger the ledger's own page reads.
 */
import { useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import { MAX_DOTS, ReviewDeck } from './deck';
import type { ReviewItem, ReviewMode } from './types';

const POS_FA: Record<string, string> = {
  noun: 'اسم', verb: 'فعل', adj: 'صفت', adv: 'قید', prep: 'حرف اضافه',
  adjective: 'صفت', adverb: 'قید', preposition: 'حرف اضافه',
  conjunction: 'حرف ربط', pronoun: 'ضمیر', determiner: 'حرف تعریف',
  number: 'عدد', interjection: 'حرف ندا', phrase: 'عبارت',
};

const VERDICTS: { label: string; fa: string; verdict: number; cls: string }[] = [
  { label: 'Again', fa: 'دوباره', verdict: 0, cls: 'again' },
  { label: 'Hard', fa: 'سخت', verdict: 1, cls: '' },
  { label: 'Good', fa: 'خوب', verdict: 2, cls: 'know' },
  { label: 'Easy', fa: 'آسان', verdict: 3, cls: 'know' },
];

interface Props {
  deck: ReviewDeck;
  speak: (text: string) => void;
}

export function ReviewPanel({ deck, speak }: Props) {
  const items = useSyncExternalStore(deck.subscribe, deck.snapshot, deck.snapshot);
  const [mode, setMode] = useState<ReviewMode>('cards');
  const [at, setAt] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [tick, setTick] = useState(0);

  /* Opening the panel is the one moment the Due line can have changed under
     it (midnight passed, another section graded a word), so the page asks for
     a repaint instead of the module guessing. */
  useEffect(() => {
    const onRefresh = () => setTick((n) => n + 1);
    window.addEventListener('fluentify:review-refresh', onRefresh);
    return () => window.removeEventListener('fluentify:review-refresh', onRefresh);
  }, []);

  const today = useMemo(() => new Date(), [tick, items]);
  const dueCount = useMemo(() => deck.due(todayKey(today)).length, [deck, today]);
  const due = useMemo(
    () => (mode === 'due' ? deck.due(todayKey(today)) : []),
    [deck, mode, today],
  );

  if (!items.length) {
    return (
      <div className="rempty">
        <span className="big" aria-hidden="true">⭐</span>
        No words saved yet.<br />
        Open any word card and tap <b>☆ Save</b> — or type{' '}
        <b>&quot;save apple to review&quot;</b>.<br />
        <bdi className="fa" lang="fa" dir="rtl">
          هنوز واژه‌ای ذخیره نشده. هر کارت واژه را باز کنید و ☆ را بزنید.
        </bdi>
      </div>
    );
  }

  const pct = deck.percent();
  const current = deck.at(at);
  const dots = items.slice(0, MAX_DOTS);

  const select = (next: ReviewMode) => {
    setMode(next);
    setAt(0);
    setFlipped(false);
  };

  const grade = (item: ReviewItem, known: boolean) => {
    deck.grade(item, known);
    setAt((n) => (n + 1 >= deck.count ? 0 : n + 1));
    setFlipped(false);
  };

  return (
    <>
      <div className="rtop">
        <button
          type="button"
          className={`rtab${mode === 'cards' ? ' on' : ''}`}
          aria-pressed={mode === 'cards'}
          onClick={() => select('cards')}
        >🃏 Cards</button>
        <button
          type="button"
          className={`rtab${mode === 'due' ? ' on' : ''}`}
          aria-pressed={mode === 'due'}
          onClick={() => select('due')}
        >⏰ Due{dueCount ? ` · ${dueCount}` : ''}</button>
        <button
          type="button"
          className={`rtab${mode === 'list' ? ' on' : ''}`}
          aria-pressed={mode === 'list'}
          onClick={() => select('list')}
        >📋 List</button>
        <div className="rprog" role="presentation">
          <i style={{ width: `${pct}%` }} />
        </div>
        <div className="rcount">{deck.mastered}/{items.length} mastered · {pct}%</div>
        <button type="button" className="rtab rdanger" onClick={() => deck.restart()}>↻ Restart</button>
        <button type="button" className="rtab rdanger" onClick={() => deck.clear()}>🗑 Empty</button>
      </div>

      {mode === 'cards' && current ? (
        <>
          <div className="rcard">
            <div className="rword">{current.en}</div>
            {current.pos ? (
              <span className="rpos">{POS_FA[current.pos] ?? current.pos}</span>
            ) : null}
            <div className={`rfa${flipped ? '' : ' rhidden'}`}>{current.fa || '—'}</div>
            {current.forms.length ? (
              <div className={`rforms${flipped ? '' : ' rhidden'}`}>
                {current.forms.join(' · ')}
              </div>
            ) : null}
            <div className="rlvl">CEFR {current.level || 'A1'}</div>
          </div>

          <div className="racts">
            <button
              type="button"
              className="rbtn play"
              title="Listen — گوش بده"
              onClick={() => speak(current.en)}
            >🔊</button>
            <button
              type="button"
              className="rbtn"
              style={{ background: 'var(--line)' }}
              onClick={() => setFlipped((f) => !f)}
            >{flipped ? '🙈 Hide' : '👁 Show meaning'}</button>
          </div>

          {flipped ? (
            <div className="racts">
              <button type="button" className="rbtn again" onClick={() => grade(current, false)}>🔁 Again</button>
              <button type="button" className="rbtn know" onClick={() => grade(current, true)}>✅ Know it</button>
            </div>
          ) : null}

          <div className="rdots" aria-hidden="true">
            {dots.map((item, i) => (
              <span
                key={item.en}
                className={`rdot${item.ok ? ' on' : ''}${i === at ? ' now' : ''}`}
              />
            ))}
          </div>
        </>
      ) : null}

      {mode === 'due' ? (
        due.length ? (
          <div className="rlist">
            {due.map(({ led, item }) => (
              <div className="rrow" key={led.k}>
                <div className="rmain">
                  <div className="ren">{led.en || item?.en || ''}</div>
                  <div className="rfa2">
                    {led.fa || item?.fa || '—'}
                    {item?.forms.length ? `   ·   ${item.forms.join(' · ')}` : ''}
                  </div>
                </div>
                <div className="racts">
                  {VERDICTS.map((v) => (
                    <button
                      key={v.label}
                      type="button"
                      className={`rbtn ${v.cls}`}
                      title={v.fa}
                      onClick={() => deck.gradeWord(led.en, v.verdict >= 2)}
                    >{v.label}</button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="rempty">
            Nothing is due today.<br />
            <bdi className="fa" lang="fa" dir="rtl">امروز چیزی برای مرور نیست.</bdi>
          </div>
        )
      ) : null}

      {mode === 'list' ? (
        <div className="rlist">
          {items.map((item) => (
            <div className={`rrow${item.ok ? ' ok' : ''}`} key={item.en}>
              <div className="rmain">
                <div className="ren">{item.en}</div>
                <div className="rfa2">
                  {item.fa || '—'}{item.forms.length ? `   ·   ${item.forms.join(' · ')}` : ''}
                </div>
              </div>
              <button
                type="button"
                className="ricon"
                title="Listen"
                onClick={() => speak(item.en)}
              >🔊</button>
              <button
                type="button"
                className="ricon del"
                title="Remove — حذف"
                onClick={() => deck.remove(item.en)}
              >✕</button>
            </div>
          ))}
        </div>
      ) : null}
    </>
  );
}

/** The ledger's day key, without reaching into it for a date formatter. */
function todayKey(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}
