/* The three pages that are not a place in the word bank: today's review, the
 * controlled practice tasks, and the evidence behind the eight states.
 *
 * Every verdict goes through the one progress ledger and the one mastery
 * ledger, so what is counted here is what the Review panel and the daily card
 * see - a self-report is never evidence, which is why the review asks for the
 * meaning and a sentence instead of a "I know it" button.
 */
import { useEffect, useMemo, useState } from 'react';
import { book, useVocab, type ReviewStep } from './store';
import { ports, readCollocations, todayKey } from './ports';
import { VocabProgress } from './progress';
import type { CollocationEntry, Mistake, UseEntry } from './types';
import { Fa, Quiz } from './parts';

const DAY = 86400000;

function hashOf(text: string): number {
  let h = 0;
  for (let at = 0; at < text.length; at += 1) h = (h * 31 + text.charCodeAt(at)) >>> 0;
  return h;
}

/** A sentence with the word taken out of the answers, and three real glosses
 *  from the same band to choose between - never invented distractors, and none
 *  that give the answer away by being a different length. */
function contextQuestion(
  entry: UseEntry,
  examples: { en: string }[],
  words: Record<string, UseEntry>,
): { sentence: string; options: string[]; answer: number } | null {
  const first = examples.find((ex) => ex.en && ex.en.trim());
  if (!first || !entry.fa) return null;
  const pool = Object.keys(words).filter((w) => {
    const other = words[w];
    return w !== entry.w && other?.fa && other.fa !== entry.fa
      && other.level === entry.level
      && Math.abs(other.fa.length - (entry.fa ?? '').length) <= 4;
  }).sort((a, b) => (a < b ? -1 : 1));
  if (pool.length < 2) return null;
  const seed = hashOf(entry.w + todayKey());
  const picks: string[] = [];
  for (let step = 0; picks.length < 2 && step < pool.length; step += 1) {
    const word = pool[(seed + step * 7) % pool.length];
    const gloss = word ? words[word]?.fa : undefined;
    if (gloss && !picks.includes(gloss)) picks.push(gloss);
  }
  if (picks.length < 2) return null;
  const options = [entry.fa, ...picks];
  const at = seed % options.length;
  const rotated = options.slice(at).concat(options.slice(0, at));
  return { sentence: first.en, options: rotated, answer: rotated.indexOf(entry.fa) };
}

function RecallStep({ word, entry, onNext }: {
  word: string;
  entry: UseEntry;
  onNext(): void;
}) {
  const [given, setGiven] = useState('');
  const [checked, setChecked] = useState(false);
  const check = () => {
    const answer = String(given).trim();
    if (!answer || checked) return;
    const gloss = entry.fa ?? '';
    const ok = answer.length >= 2
      && (gloss.includes(answer) || answer.includes((gloss.split(/[،,/]/)[0] ?? '').trim()));
    setChecked(true);
    book.proof(word, 'recall', ok);
  };
  return (
    <div className="vlbody">
      <div className="vlbig">
        <b>{word}</b>
        {entry.ipa ? <span className="vipa">{`/${entry.ipa}/`}</span> : null}
        <button
          type="button"
          className="vplay"
          aria-label={`Hear ${word}`}
          onClick={() => book.speak(word)}
        >
          {'\ud83d\udd0a'}
        </button>
      </div>
      <p className="vlmeta">Say or type the meaning, then check.</p>
      <input
        className="vlinput"
        type="text"
        placeholder={'Meaning in Persian\u2026'}
        autoComplete="off"
        dir="rtl"
        value={given}
        onChange={(e) => setGiven(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter') check(); }}
      />
      {!checked ? (
        <button type="button" className="vlgo" onClick={check}>Check</button>
      ) : (
        <>
          <div className="vlanswer"><Fa>{entry.fa}</Fa></div>
          <button type="button" className="vlgo" onClick={onNext}>
            {'Use it in a sentence \u2192'}
          </button>
        </>
      )}
    </div>
  );
}

function ProduceStep({ word, entry, onDone }: {
  word: string;
  entry: UseEntry;
  onDone(): void;
}) {
  const [text, setText] = useState('');
  const [saved, setSaved] = useState(false);
  const task = (entry.use ?? [])[0];
  return (
    <div className="vlbody">
      <p className="vlq">{`Use "${word}" in your own sentence.`}</p>
      {task ? (
        <>
          <p className="vlmeta">{task.frame}</p>
          <p className="vlexample">{task.example}</p>
        </>
      ) : null}
      {saved ? (
        <>
          <p className="vlok">Saved.</p>
          <button type="button" className="vlgo" onClick={onDone}>{'Done for now \u2192'}</button>
        </>
      ) : (
        <>
          <input
            className="vlinput"
            type="text"
            placeholder={'Your sentence\u2026'}
            autoComplete="off"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <button
            type="button"
            className="vlgo"
            onClick={() => {
              if (String(text).trim().split(/\s+/).length < 3) return;
              book.proof(word, 'produce', true);
              if (task) book.proof(word, 'practice', true);
              setSaved(true);
            }}
          >
            I wrote it
          </button>
          <button type="button" className="vllink" onClick={onDone}>Skip this step</button>
        </>
      )}
    </div>
  );
}

export function ReviewView() {
  const snap = useVocab();
  const due = useMemo(() => book.dueWords(30), [snap.version]);
  const master = book.masteryStats();
  const review = snap.review;
  const step: ReviewStep = review?.step ?? 'recognize';
  const entry = review ? book.entry(review.word) : null;
  const [examples, setExamples] = useState<{ en: string }[]>([]);

  useEffect(() => {
    if (!review || step !== 'recognize') return;
    let live = true;
    ports().json<{ words: Record<string, { examples?: { en: string }[] }> }>('vocab_examples')
      .then((doc) => {
        if (!live) return;
        setExamples(doc.words[String(review.word).toLowerCase()]?.examples ?? []);
      })
      .catch(() => { if (live) setExamples([]); });
    return () => { live = false; };
  }, [review, step]);

  useEffect(() => {
    if (!review && due.length) book.startReview(due[0]?.word ?? null);
  }, [review, due]);

  if (!due.length && !review) {
    return (
      <div className="vlnone">
        <b>Nothing is due.</b>
        <p>
          {master.total
            ? 'Open a word page and it enters the line; the next review comes back when the interval says so.'
            : 'Words you open or save to review appear here when they are ready to come back.'}
        </p>
        {master.next ? <p className="vlmeta">{`Next review: ${master.next}`}</p> : null}
      </div>
    );
  }
  if (!review || !entry) return null;

  const question = contextQuestion(entry, examples, snap.use?.words ?? {});

  return (
    <div className="vlcard">
      <div className="vlcardhead">
        <span className="vlleaf">Review</span>
        <b>{String(due.length)}</b>
        <span className="vlmeta">due today</span>
      </div>
      {step !== 'recognize' && step !== 'recall' ? (
        <ProduceStep word={review.word} entry={entry} onDone={() => book.finishReview()} />
      ) : step === 'recall' ? (
        <RecallStep
          word={review.word}
          entry={entry}
          onNext={() => book.stepReview('produce')}
        />
      ) : question ? (
        <div className="vlbody">
          <p className="vlctxline">{question.sentence}</p>
          <Quiz
            prompt={`What does "${review.word}" mean here?`}
            options={question.options}
            answer={question.answer}
            onPick={(ok) => {
              book.proof(review.word, 'recognize', ok);
              book.gradeReview(review.word, ok);
            }}
          />
          <button
            type="button"
            className="vlgo"
            onClick={() => book.stepReview('recall')}
          >
            {'Next: say the meaning \u2192'}
          </button>
        </div>
      ) : (
        <div className="vlbody">
          <RecallStep word={review.word} entry={entry} onNext={() => book.stepReview('produce')} />
        </div>
      )}
    </div>
  );
}

/* ---- practice ---------------------------------------------------------- */

let practiceItem: { kind: string; item: unknown } | null = null;

export function PracticeView() {
  const snap = useVocab();
  const [kind, setKind] = useState('collocation');
  const [item, setItem] = useState<unknown>(practiceItem?.kind === kind ? practiceItem.item : null);
  void snap;

  useEffect(() => {
    if (kind === 'collocation') {
      readCollocations().then((doc) => {
        const rows = (doc.entries ?? []).filter((row) => row.blank && row.answer
          && (row.wrong ?? []).length
          && book.entry(String(row.answer)) !== null);
        if (!rows.length) return;
        setItem(rows[Math.floor(Date.now() / DAY) % rows.length] ?? null);
      }).catch(() => {});
      return;
    }
    if (kind === 'bridge') {
      const traps = snap.use?.bridge ?? [];
      if (traps.length) setItem(traps[Math.floor(Date.now() / DAY) % traps.length] ?? null);
      return;
    }
    const words = Object.values(snap.use?.words ?? {}).filter((w) => (w.fam ?? []).length);
    if (words.length) setItem(words[Math.floor(Date.now() / DAY) % words.length] ?? null);
  }, [kind, snap.use]);

  const next = (
    <button
      type="button"
      className="vlgo"
      onClick={() => {
        const order = ['collocation', 'bridge', 'family'];
        const at = order.indexOf(kind);
        setKind(order[(at + 1) % order.length] ?? 'collocation');
        setItem(null);
      }}
    >
      {'Try another \u2192'}
    </button>
  );

  return (
    <>
      <div className="vlcardhead">
        <span className="vlleaf">Practice</span>
        <span className="vlmeta">{'collocation \u00b7 natural English \u00b7 word family'}</span>
      </div>
      <div className="vlbody">
        {kind === 'collocation' ? <Collocation item={item as CollocationEntry | null} next={next} />
          : kind === 'bridge' ? <Bridge trap={item as Mistake | null} next={next} />
            : <Family entry={item as UseEntry | null} next={next} />}
      </div>
    </>
  );
}

function Collocation({ item, next }: { item: CollocationEntry | null; next: React.ReactNode }) {
  if (!item || !item.answer) return <p className="vlmeta">Reading the collocations{'\u2026'}</p>;
  const options = [item.answer, ...(item.wrong ?? [])];
  const mixed = options.map((x, i) => ({ x, i }))
    .sort((a, b) => (a.x.length + a.i) % 2 - (b.x.length + b.i) % 2);
  const answer = mixed.findIndex((o) => o.i === 0);
  return (
    <>
      <Quiz
        prompt={`Build the natural expression:  ${item.blank ?? ''}`}
        options={mixed.map((o) => o.x)}
        answer={answer}
        why={item.fa ? `Natural English pairs "${item.answer}" with this noun.` : ''}
        onPick={(ok) => book.proof(String(item.answer), 'practice', ok)}
      />
      <p className="vlexample">
        {item.phrase}
        {item.fa ? <Fa>{item.fa}</Fa> : null}
      </p>
      {item.example?.en ? <p className="vlmeta">{item.example.en}</p> : null}
      {next}
    </>
  );
}

function Bridge({ trap, next }: { trap: Mistake | null; next: React.ReactNode }) {
  if (!trap) return <p className="vlmeta">No Persian bridge is stored yet.</p>;
  const natural = useMemo(() => Math.random() < 0.5, [trap]);
  const options = natural ? [trap.good, trap.bad] : [trap.bad, trap.good];
  return (
    <>
      <p className="vlmeta">{'Persian Bridge \u00b7 which one is natural English?'}</p>
      <Quiz prompt="" options={options} answer={options.indexOf(trap.good)} why={trap.why} onPick={() => {}} />
      {next}
    </>
  );
}

function Family({ entry, next }: { entry: UseEntry | null; next: React.ReactNode }) {
  const snap = useVocab();
  if (!entry) return <p className="vlmeta">Reading the word knowledge{'\u2026'}</p>;
  const fam = entry.fam ?? [];
  const target = fam[0];
  if (!target) return null;
  const others = Object.values(snap.use?.words ?? {})
    .filter((w) => w.w !== entry.w && (w.fam ?? []).length)
    .slice(0, 12)
    .map((w) => (w.fam ?? [])[0]?.w ?? '')
    .filter(Boolean);
  const options = [target.w, ...others.filter((o) => o !== target.w).slice(0, 2)];
  const mixed = options.map((x, i) => ({ x, i }))
    .sort((a, b) => (a.i * 3 + a.x.length) % 4 - (b.i * 3 + b.x.length) % 4);
  return (
    <>
      <p className="vlmeta">Word anatomy</p>
      <Quiz
        prompt={`Which word is the ${target.pos} form of "${entry.w}"?`}
        options={mixed.map((o) => o.x)}
        answer={mixed.findIndex((o) => o.i === 0)}
        onPick={(ok) => book.proof(entry.w, 'practice', ok)}
      />
      <p className="vlexample">{fam.map((f) => `${f.w} (${f.pos})`).join(' \u00b7 ')}</p>
      {next}
    </>
  );
}

/* ---- progress ---------------------------------------------------------- */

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
    <div className="vlprog">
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
            <b>{row.word}</b>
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
