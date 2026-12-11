/* The grammar panel, as React components.
 *
 * Same markup and classes as the page's own (.gbtn, .gcard, .gq, .gex, .vbar,
 * .vnode, .gdash, .gref): the stylesheet already styles them, so the panel
 * looks the same as before. What changed is who builds it - React, with keys
 * and no string-built DOM - and that the shelf, the lesson, the drill and the
 * dashboard are one tree over one store, so they cannot disagree.
 *
 * The lesson teaches first: the scene, the pattern, the Persian contrast,
 * the common mistakes, then the drill buttons. The full reference (forms,
 * uses, examples) stays folded away below, as it was.
 */
import { useMemo, useRef, useState, useSyncExternalStore } from 'react';
import {
  LEVEL_NAMES,
  answerMatches,
  noMark,
  norm,
  plain,
  splitForm,
  type GrammarBook,
} from './store';
import { SearchCount, SearchEmpty } from './search';
import type { DrillItem, GrammarTopic, Pair, Stage } from './types';

const LABELS: Record<string, string> = {
  Structure: 'ساختار',
  'How it works': 'چطور کار می‌کند',
  'When to use it': 'کجا به کار می‌رود',
  Examples: 'نمونه‌ها',
  Remember: 'یادت باشد',
  Practice: 'تمرین',
  Exam: 'آزمون',
  Result: 'نتیجه',
};

const KIND_LABEL: Record<string, string> = {
  fix: 'Correct this sentence',
  translate: 'Translate into English',
  order: 'Put the words in order',
  choose: 'Choose the correct sentence',
  gap: '',
};

/* **bold** inside a lesson line, as the old marked() helper drew it. */
export function Marked({ text }: { text: string }) {
  const parts = String(text || '').split(/(\*\*[^*]+\*\*)/);
  return (
    <>
      {parts.map((part, i) =>
        part.startsWith('**') && part.endsWith('**')
          ? <b key={i}>{part.slice(2, -2)}</b>
          : <span key={i}>{part}</span>,
      )}
    </>
  );
}

function Fa({ text, cls }: { text: string; cls?: string }) {
  const clsName = cls ? `fa ${cls}` : 'fa';
  return <span className={clsName} dir="rtl" lang="fa">{text}</span>;
}

function TopBar({ back, titleEn, titleFa, meta, onBack }: {
  back: string; titleEn: string; titleFa?: string | null; meta?: string | null;
  onBack: () => void;
}) {
  return (
    <div className="stbar vbar">
      <button type="button" className="rdback vback" onClick={onBack}>{'‹ '}{back}</button>
      <div className="vhead">
        <b>{titleEn}</b>
        {titleFa ? <Fa text={titleFa} /> : null}
      </div>
      {meta ? <span className="vlevel">{meta}</span> : null}
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rdsec vnode">
      <div className="rdlabel">
        {title}
        {LABELS[title] ? <Fa text={LABELS[title]!} /> : null}
      </div>
      {children}
    </div>
  );
}

function DashboardCard({ book, onOpen }: { book: GrammarBook; onOpen: (t: GrammarTopic) => void }) {
  // Not memoised on the book alone: the book is one object for the life of
  // the panel, so a memo keyed on it would keep the first paint's numbers
  // (taken before the lessons arrived) forever.
  const d = book.dashboard();
  if (book.isKids() || !d.hasAnything) return null;
  return (
    <div className="gdash">
      <div className="gdash-h">
        <b>Your grammar</b>
        <Fa text="گرامر شما" />
      </div>
      {d.due.length ? (
        <div className="gdash-due">
          <span className="gdash-lab">Due for review</span>
          {d.due.map(({ id, topic }) => (
            <button
              key={id}
              type="button"
              className="gdash-chip"
              onClick={() => onOpen(topic)}
            >
              {(topic.gid || '') + ' ' + topic.title_en}
            </button>
          ))}
          {d.dueTotal > 4 ? <span className="gdash-more">{'+' + (d.dueTotal - 4)}</span> : null}
        </div>
      ) : null}
      {d.tags.length ? (
        <div className="gdash-weak">
          {d.tags.map(({ tag, n }) => (
            <div className="gdash-line" key={tag}>
              {'You have missed ' + tag + ' ' + n + (n === 1 ? ' time' : ' times') + ' this week.'}
            </div>
          ))}
        </div>
      ) : null}
      {(d.pctFirst !== null || d.seen7 > 0 || d.seen21 > 0 || d.perLesson) ? (
        <div className="gdash-figs">
          {d.pctFirst !== null ? (
            <div className="gdash-fig">
              <b>{d.pctFirst + '%'}</b>
              <span>first attempt</span>
              <em><Fa text="تلاش اول" /></em>
            </div>
          ) : null}
          {d.seen7 ? (
            <div className="gdash-fig">
              <b>{d.held7 + ' / ' + d.seen7}</b>
              <span>held at 7 days</span>
              <em><Fa text="یادآوری هفتگی" /></em>
            </div>
          ) : null}
          {d.seen21 ? (
            <div className="gdash-fig">
              <b>{d.held21 + ' / ' + d.seen21}</b>
              <span>held at 21 days</span>
              <em><Fa text="یادآوری ۲۱ روزه" /></em>
            </div>
          ) : null}
          {d.perLesson ? (
            <div className="gdash-fig">
              <b>{d.perLesson}</b>
              <span>per lesson</span>
              <em><Fa text="هر درس" /></em>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

/* A structure row is written "Affirmative: Subject + V1 (add -s / -es)"; the
   reference keeps the name and the formula apart, English and Persian both. */
function RefFormCard({ r, i }: { r: Pair; i: number }) {
  const f = splitForm(r);
  return (
    <div className="gref-form">
      <div className="gref-formk">
        {f.label || 'Form ' + (i + 1)}
        {f.faLabel ? <em>{f.faLabel}</em> : null}
      </div>
      <div className="gref-forme">{f.body}</div>
      {f.faBody ? <Fa text={f.faBody} cls="gref-fat" /> : null}
    </div>
  );
}

function RefStepHead({ n, en, fa }: { n: number; en: string; fa: string }) {
  return (
    <div className="gref-h">
      <span className="gref-n" aria-hidden="true">{n}</span>
      <div className="gref-ht">
        <b>{en}</b>
        <Fa text={fa} cls="gref-htf" />
      </div>
    </div>
  );
}

function LessonView({ book, topic, onStart, onBack }: {
  book: GrammarBook;
  topic: GrammarTopic;
  onStart: (stage: Stage) => void;
  onBack: () => void;
}) {
  const drill = useMemo(() => book.items(topic, 'practice'), [book, topic]);
  const quick = useMemo(() => book.items(topic, 'quick'), [book, topic]);
  const exam = topic.exam || [];
  const due = book.isDue(topic);
  const meta = [topic.gid, topic.level, (topic.minutes || 3) + ' min']
    .filter(Boolean).join(' · ');
  const pattern = (topic.structure || [])[0];
  const rest = (topic.structure || []).slice(1);
  const refForms = (topic.structure || []).filter((r) => r && r.en);
  const refHow = (topic.explain || []).filter((r) => r && r.en);
  const refWhen = (topic.function || []).filter((r) => r && r.en);
  const refEx = (topic.examples || []).filter((r) => r && r.en);
  const remember = topic.tip?.en ? topic.tip : null;
  const count = [
    refForms.length ? refForms.length + ' forms' : '',
    refWhen.length ? refWhen.length + ' uses' : '',
    refEx.length ? refEx.length + ' examples' : '',
  ].filter(Boolean).join(' · ');
  let stop = 0;
  const nextStop = () => { stop += 1; return stop; };

  return (
    <>
      <TopBar back="Grammar" titleEn={topic.title_en} titleFa={topic.title_fa} meta={meta} onBack={onBack} />

      {(topic.scene?.en || (topic.context || []).length) ? (
        <Section title="In context">
          <div className="gctx">
            {topic.scene?.en ? (
              <>
                <p className="gctx-scene">{plain(topic.scene.en)}</p>
                <p className="gctx-scenef"><Fa text={plain(topic.scene.fa || '')} /></p>
              </>
            ) : null}
            {(topic.context || []).slice(0, 3).map((c, i) => (
              <span key={i}>
                <p className="gctx-s">{plain(c.en)}</p>
                <p className="gctx-f"><Fa text={plain(c.fa)} /></p>
              </span>
            ))}
          </div>
        </Section>
      ) : null}

      {(pattern || topic.tip?.en) ? (
        <Section title="The pattern">
          <div className="gpat">
            {pattern ? (() => {
              const head = splitForm(pattern);
              return (
                <>
                  <div className="gpat-f">{head.body}</div>
                  <div className="gpat-ff"><Fa text={head.faBody} /></div>
                </>
              );
            })() : null}
            {rest.length ? (
              <div className="gforms">
                {rest.map((r, i) => {
                  const f = splitForm(r);
                  return (
                    <div className="gform" key={i}>
                      <div className="gform-k">
                        {f.label}
                        {f.faLabel ? <em>{f.faLabel}</em> : null}
                      </div>
                      <div className="gform-v">
                        <div className="gform-e">{f.body}</div>
                        <div className="gform-f"><Fa text={f.faBody} /></div>
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : null}
            {topic.tip?.en ? (
              <>
                <p className="gpat-n">{plain(topic.tip.en)}</p>
                <p className="gpat-nf"><Fa text={plain(topic.tip.fa)} /></p>
              </>
            ) : null}
          </div>
        </Section>
      ) : null}

      {topic.contrast?.en ? (
        <Section title="Persian contrast">
          <div className="gwarn">
            <span className="gwarn-i">{'\u26a0'}</span>
            <div className="gwarn-b">
              <p className="gwarn-t">{plain(topic.contrast.en)}</p>
              <p className="gwarn-f"><Fa text={plain(topic.contrast.fa || '')} /></p>
            </div>
          </div>
          {(topic.contrast.pairs || []).filter((x) => x && x.fa && x.en).length ? (
            <div className="gpairs">
              {(topic.contrast.pairs || []).filter((x) => x && x.fa && x.en).map((x, i) => (
                <div className="gpair" key={i}>
                  <div className="gpair-fa"><Fa text={plain(x.fa)} /></div>
                  {x.literal ? <div className="gpair-x">{'\u2717 ' + plain(x.literal)}</div> : null}
                  <div className="gpair-ok">{'\u2713 ' + plain(x.en)}</div>
                  {x.why?.en ? (
                    <p className="gpair-y">
                      {plain(x.why.en)}
                      {x.why.fa ? <> <Fa text={plain(x.why.fa)} /></> : null}
                    </p>
                  ) : null}
                </div>
              ))}
            </div>
          ) : null}
        </Section>
      ) : null}

      {(topic.mistakes || []).length ? (
        <Section title="Common mistakes">
          <div className="gmis">
            {(topic.mistakes || []).map((m, i) => (
              <div className="gmis-r" key={i}>
                <div className="gmis-w">{'\u274c ' + m.wrong}</div>
                <div className="gmis-a">{'\u2705 ' + m.right}</div>
                {m.why?.en ? (
                  <>
                    <p className="gmis-y">{plain(m.why.en)}</p>
                    <p className="gmis-yf"><Fa text={plain(m.why.fa || '')} /></p>
                  </>
                ) : null}
                {m.tag ? <span className="gmis-tag">{m.tag}</span> : null}
              </div>
            ))}
          </div>
        </Section>
      ) : null}

      <Section title="Practice">
        <div className="gex">
          <div className="gacts">
            <button type="button" className="gstart" onClick={() => onStart('practice')}>
              {'\u270f\ufe0f Practice — ' + drill.length + ' items'}
            </button>
            <button type="button" className="gstart ghost" onClick={() => onStart('quick')}>
              {'\u26a1 Quick check — ' + quick.length}
            </button>
            {exam.length ? (
              <button
                type="button"
                className="gstart ghost"
                disabled={!book.unlocked(topic)}
                onClick={book.unlocked(topic) ? () => onStart('exam') : undefined}
              >
                {'🎓 Exam — ' + exam.length + ' questions'}
              </button>
            ) : null}
          </div>
          <div className="gnote">
            {due
              ? 'Due for review today — the quick check books the next one.'
              : 'The quick check comes back at 1, 3, 7 and 21 days. A miss restarts it.'}
          </div>
        </div>
      </Section>

      <details className="gref vnode">
        <summary className="gref-s">
          <b className="gref-st">Reference</b>
          <span className="gref-sd">forms · uses · examples</span>
        </summary>
        <div className="gref-b">
          <p className="gref-lead">
            <span>Read it in order, or jump to the part you need.</span>
            {count ? <b className="gref-count">{count}</b> : null}
          </p>

          {refForms.length ? (
            <div className="gref-step" data-kind="forms">
              <RefStepHead n={nextStop()} en="The forms" fa="ساختارها" />
              <div className="gref-forms">
                {refForms.map((r, i) => <RefFormCard key={i} r={r} i={i} />)}
              </div>
            </div>
          ) : null}
          {refHow.length ? (
            <div className="gref-step" data-kind="how">
              <RefStepHead n={nextStop()} en="How it is built" fa="چطور ساخته می‌شود" />
              <div className="gref-list-step">
                {refHow.map((r) => (
                  <div className="gref-row" key={r.en}>
                    <span className="gref-rn" />
                    <div className="gref-rb">
                      <p className="gref-en"><Marked text={r.en} /></p>
                      {r.fa ? <Fa text={noMark(r.fa)} cls="gref-fat" /> : null}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
          {refWhen.length ? (
            <div className="gref-step" data-kind="when">
              <RefStepHead n={nextStop()} en="When to use it" fa="کجا به کار می‌رود" />
              <div className="gref-list-step">
                {refWhen.map((r, i) => (
                  <div className="gref-row" key={r.en}>
                    <span className="gref-rn">{i + 1}</span>
                    <div className="gref-rb">
                      <p className="gref-en"><Marked text={r.en} /></p>
                      {r.fa ? <Fa text={noMark(r.fa)} cls="gref-fat" /> : null}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
          {refEx.length ? (
            <div className="gref-step" data-kind="examples">
              <RefStepHead n={nextStop()} en="Examples" fa="مثال‌ها" />
              <div className="gref-list-step">
                {refEx.map((r, i) => (
                  <div className="gref-row" key={r.en}>
                    <span className="gref-rn">{i + 1}</span>
                    <div className="gref-rb">
                      <p className="gref-en gref-quote"><Marked text={r.en} /></p>
                      {r.fa ? <Fa text={noMark(r.fa)} cls="gref-fat" /> : null}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
          {remember ? (
            <div className="gref-step" data-kind="tip">
              <RefStepHead n={nextStop()} en="Remember" fa="نکته" />
              <div className="gref-tip">
                <p className="gref-en"><Marked text={remember.en} /></p>
                {remember.fa ? <Fa text={noMark(remember.fa)} cls="gref-fat" /> : null}
              </div>
            </div>
          ) : null}
        </div>
      </details>
    </>
  );
}


function BlankQuestion({ text }: { text: string }) {
  const parts = String(text || '').split(/_{2,}/);
  return (
    <div className="gq">
      {parts.map((part, i) => (
        <span key={i}>
          {i > 0 ? <span className="gblank" /> : null}
          {part}
        </span>
      ))}
    </div>
  );
}

interface FeedbackState {
  kind: 'warn' | 'ok' | 'no';
  text: string;
}


function DrillView({ book, topic, stage, list, onLesson, onFinish }: {
  book: GrammarBook;
  topic: GrammarTopic;
  stage: Stage;
  list: DrillItem[];
  onLesson: () => void;
  onFinish: (score: number, firstOk: number, started: number) => void;
}) {
  const [i, setI] = useState(0);
  const [score, setScore] = useState(0);
  const [firstOk, setFirstOk] = useState(0);
  const [answered, setAnswered] = useState(false);
  const [feedback, setFeedback] = useState<FeedbackState | null>(null);
  const [picked, setPicked] = useState<number[]>([]);
  const [typed, setTyped] = useState('');
  const [chosen, setChosen] = useState<string | null>(null);
  const startedRef = useRef(0);
  if (startedRef.current === 0) startedRef.current = Date.now();

  const total = list.length;
  const q = list[i];
  const label = stage === 'exam' ? 'Exam' : stage === 'quick' ? 'Quick check' : 'Practice';

  if (!q) return null;

  const settle = (ok: boolean, gaveUp: boolean) => {
    if (answered) return;
    setAnswered(true);
    const isFirst = !gaveUp;
    if (ok) {
      setScore((s) => s + 1);
      if (isFirst) setFirstOk((f) => f + 1);
    } else if (q.tag) {
      book.noteMiss(q.tag);
    }
    if (ok) {
      setFeedback({ kind: 'ok', text: '\u2705 Correct' });
    } else {
      setFeedback({
        kind: 'no',
        text: (gaveUp ? '💡 Answer: ' : '\u274c Not quite — answer: ') + (q.a || []).join(' / ') +
          (q.why?.en ? ' — ' + q.why.en : ''),
      });
    }
  };

  const checkTyped = () => {
    const value = q.kind === 'order'
      ? picked.map((k) => q.chips![k]).join(' ').trim()
      : typed.trim();
    if (!value) {
      setFeedback({
        kind: 'warn',
        text: q.kind === 'order'
          ? 'Put the words in order first. / اول واژه‌ها را بچین.'
          : 'Type an answer first. / اول پاسخ را بنویس.',
      });
      return;
    }
    const ok = answerMatches(norm(value), (q.a || []).map(norm));
    settle(ok, false);
  };

  const next = () => {
    const nextI = i + 1;
    if (nextI >= total) {
      onFinish(score, firstOk, startedRef.current);
      return;
    }
    setI(nextI);
    setAnswered(false);
    setFeedback(null);
    setPicked([]);
    setTyped('');
    setChosen(null);
  };

  return (
    <>
      <TopBar back={topic.title_en} titleEn={label + ' · ' + (i + 1) + ' / ' + total} titleFa={topic.title_fa} onBack={onLesson} />
      <Section title={label}>
        <div className="gex">
          <div className="gprogress">
            <i style={{ width: Math.round((i / total) * 100) + '%' }} />
          </div>
          <div className="gcount">{(i + 1) + ' / ' + total}</div>
          <div className="gcard">
            {KIND_LABEL[q.kind] ? <div className="gkind">{KIND_LABEL[q.kind]}</div> : null}

            {q.kind === 'order' && (q.chips || []).length ? (
              <>
                <div className="gorder" role="group" aria-label="Your sentence">
                  {!picked.length ? (
                    <span className="gorder-h">Tap the words in order — واژه‌ها را به ترتیب بزن</span>
                  ) : null}
                  {picked.map((k, at) => (
                    <button
                      key={at}
                      type="button"
                      className="gchip word placed"
                      aria-label={q.chips![k] + ' — tap to take it back'}
                      onClick={() => { if (!answered) setPicked((p) => p.filter((_, x) => x !== at)); }}
                    >
                      {q.chips![k]}
                    </button>
                  ))}
                </div>
                <div className="gchips" role="group" aria-label="Words to put in order">
                  {q.chips!.map((w, k) => {
                    const used = picked.indexOf(k) >= 0;
                    return (
                      <button
                        key={k}
                        type="button"
                        className={'gchip word' + (used ? ' used' : '')}
                        disabled={used || answered}
                        onClick={() => { if (!answered && picked.indexOf(k) < 0) setPicked((p) => [...p, k]); }}
                      >
                        {w}
                      </button>
                    );
                  })}
                </div>
              </>
            ) : q.kind === 'choose' ? (
              <div className="gopts">
                {(q.options || []).slice().sort(() => Math.random() - 0.5).map((opt) => (
                  <button
                    key={opt}
                    type="button"
                    className={'gopt' + (chosen === opt ? ' picked' : '')}
                    disabled={answered}
                    onClick={() => {
                      if (answered) return;
                      setChosen(opt);
                      settle(answerMatches(norm(opt), (q.a || []).map(norm)), false);
                    }}
                  >
                    {opt}
                  </button>
                ))}
              </div>
            ) : (
              <>
                {q.kind === 'translate' ? (
                  <div className="gq"><Fa text={q.q?.fa || ''} /></div>
                ) : q.kind === 'gap' ? (
                  <>
                    <BlankQuestion text={q.q?.en || ''} />
                    {q.q?.fa ? <div className="gqfa"><Fa text={q.q.fa} /></div> : null}
                  </>
                ) : (
                  <div className="gq">{q.show || ''}</div>
                )}
                <input
                  className="ginput"
                  type="text"
                  autoComplete="off"
                  spellCheck={false}
                  placeholder="Type the answer… / پاسخ را بنویس…"
                  aria-label="Answer"
                  value={typed}
                  disabled={answered}
                  onChange={(e) => setTyped(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key !== 'Enter') return;
                    e.preventDefault();
                    if (answered) next(); else checkTyped();
                  }}
                />
              </>
            )}

            <div
              className={'gfeedback' + (feedback ? ' ' + feedback.kind : '')}
              role="status"
              hidden={!feedback}
            >
              {feedback?.text || ''}
            </div>

            <div className="gacts">
              {!answered ? (
                <>
                  <button type="button" className="gstart" onClick={checkTyped}>Check</button>
                  <button type="button" className="gskip" onClick={() => settle(false, true)}>Show the answer</button>
                </>
              ) : (
                <button type="button" className="gstart" onClick={next} autoFocus>
                  {i + 1 === total ? 'Finish' : 'Next'}
                </button>
              )}
            </div>
          </div>
        </div>
      </Section>
    </>
  );
}


function ResultView({ book, topic, stage, score, total, booked, onLesson, onAgain, onExam }: {
  book: GrammarBook;
  topic: GrammarTopic;
  stage: Stage;
  score: number;
  total: number;
  booked: ReturnType<GrammarBook['schedule']> | null;
  onLesson: () => void;
  onAgain: () => void;
  onExam: () => void;
}) {
  void book;
  const percent = total ? Math.round((score / total) * 100) : 0;
  const perfect = score === total && total > 0;
  const title = stage === 'exam' ? 'Exam result' : stage === 'quick' ? 'Quick check result' : 'Practice result';
  let message = '';
  if (stage === 'quick') {
    const rec = booked?.rec;
    const days = rec ? Math.max(1, Math.round((rec.due - Date.now()) / 864e5)) : 1;
    message = perfect
      ? 'All recalled. Next check in ' + days + (days === 1 ? ' day' : ' days') + '.'
      : 'Not held this time — the lesson comes back tomorrow, and the drill is below.';
  } else if (stage === 'practice') {
    message = perfect
      ? 'Clean run — the exam is unlocked.'
      : 'Every answer has to be right in one run. Try again to open the exam.';
  } else {
    message = percent >= 80
      ? 'Exam complete — a strong result.'
      : 'Exam complete. Read the lesson again, then run the practice.';
  }
  return (
    <>
      <TopBar back={topic.title_en} titleEn={title} titleFa={topic.title_fa} meta={score + ' / ' + total} onBack={onLesson} />
      <Section title="Result">
        <div className="gex">
          <div className="gcard gres">
            <div className="gscore">{score + ' / ' + total}</div>
            <div className="gpercent">{percent + '%'}</div>
            <div className="gresultmsg">{message}</div>
            <div className="gacts">
              <button type="button" className="gstart ghost" onClick={onAgain}>Try again</button>
              <button type="button" className="gstart ghost" onClick={onLesson}>Back to the lesson</button>
              {stage === 'practice' && perfect && (topic.exam || []).length ? (
                <button type="button" className="gstart" onClick={onExam}>{'🎓 Start the exam'}</button>
              ) : null}
            </div>
          </div>
        </div>
      </Section>
    </>
  );
}

/* One lesson card, as the shelf drew it: the band, the English name, the
   Persian name under it, and the two actions on a footer. */
function LessonCards({ book, rows, level, onOpen, onStart }: {
  book: GrammarBook;
  rows: GrammarTopic[];
  level?: string;
  onOpen: (t: GrammarTopic) => void;
  onStart: (t: GrammarTopic, stage: Stage) => void;
}) {
  return (
    <>
      {rows.map((t) => {
        const lv = t.level || level || 'other';
        const n = book.count(t);
        const open = book.examUnlocked(t);
        return (
          <div className="gbtn" data-topic={t.id} data-level={lv} key={t.id}>
            <button
              type="button"
              className="gmain"
              title={t.title_en + ' — ' + t.title_fa}
              onClick={() => onOpen(t)}
            >
              <span className="gb-top">
                <span className="gb-lv">{lv}</span>
                <span className="gb-open">{'\u203a'}</span>
              </span>
              <span className="gb-t">{t.title_en}</span>
              <span className="fa gb-fa">{t.title_fa}</span>
            </button>
            <div className="gacts" data-nosearch="1">
              <button
                type="button"
                className="go"
                title={n + ' practice questions — ' + t.title_en}
                aria-label={'Practice ' + t.title_en}
                onClick={() => onStart(t, 'practice')}
              >
                {'Practice ' + n}
              </button>
              <button
                type="button"
                className={'go exam' + (open ? '' : ' locked')}
                title={
                  open
                    ? (t.exam_n || 0) + ' exam questions — ' + t.title_en
                    : (t.exam_n || 0) + ' exam questions (locked — finish the practice first)'
                }
                aria-label={'Exam ' + t.title_en}
                onClick={() => onStart(t, open ? 'exam' : 'practice')}
              >
                {'Exam ' + (t.exam_n || 0)}
              </button>
            </div>
          </div>
        );
      })}
    </>
  );
}

/* The shelf's first page: one card per CEFR band, the way Vocabulary and the
   library open. A band opens its own page of lessons, so the forty-eight
   lessons are six short pages and not one long scroll. */
function LevelsView({ book, onPick }: {
  book: GrammarBook;
  onPick: (level: string) => void;
}) {
  const rows = new Map<string, { n: number; done: number }>();
  for (const t of book.topicList()) {
    const lv = t.level || 'other';
    const row = rows.get(lv) ?? { n: 0, done: 0 };
    row.n += 1;
    if (book.done(t.id)) row.done += 1;
    rows.set(lv, row);
  }
  const known = Object.keys(LEVEL_NAMES).filter((lv) => rows.has(lv));
  const rest = [...rows.keys()].filter((lv) => !known.includes(lv)).sort();
  return (
    <div className="domains" id="gtopics">
      <div className="gtopic">
        {[...known, ...rest].map((lv) => {
          const band = LEVEL_NAMES[lv];
          const row = rows.get(lv)!;
          return (
            <div className="gbtn" data-level={lv} key={lv}>
              <button
                type="button"
                className="gmain"
                title={lv + ' — ' + (band ? band[0] : lv)}
                onClick={() => onPick(lv)}
              >
                <span className="gb-top">
                  <span className="gb-lv">{lv}</span>
                  <span className="gb-open">{'\u203a'}</span>
                </span>
                <span className="gb-t">{band ? band[0] : lv}</span>
                {band ? <span className="fa gb-fa">{band[1]}</span> : null}
                <span className="gb-foot">
                  <span className="n">{row.n}</span>
                  {row.n === 1 ? ' lesson' : ' lessons'}
                  {row.done ? <><span>·</span><span className="n">{row.done}</span>{' done'}</> : null}
                </span>
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/* One band's lessons, and the way back to the bands. */
function LevelView({ book, level, onOpen, onStart, onBack }: {
  book: GrammarBook;
  level: string;
  onOpen: (t: GrammarTopic) => void;
  onStart: (t: GrammarTopic, stage: Stage) => void;
  onBack: () => void;
}) {
  const band = LEVEL_NAMES[level];
  const rows = book.topicList().filter((t) => (t.level || 'other') === level);
  return (
    <>
      <div className="stbar vbar">
        <button type="button" className="rdback vback" onClick={onBack}>{'‹ '}Grammar</button>
        <div className="vhead">
          <b>{level + ' · ' + (band ? band[0] : level)}</b>
          {band ? <Fa text={band[1]} /> : null}
        </div>
        <span className="vlevel">{rows.length + (rows.length === 1 ? ' lesson' : ' lessons')}</span>
      </div>
      <div className="domains" id="gtopics">
        <div className="gtopic">
          <LessonCards book={book} rows={rows} level={level} onOpen={onOpen} onStart={onStart} />
        </div>
      </div>
    </>
  );
}

export type GrammarRoute =
  | { kind: 'shelf' }
  | { kind: 'level'; level: string }
  | { kind: 'lesson'; topic: GrammarTopic; fromLevel?: string | null }
  | { kind: 'drill'; topic: GrammarTopic; stage: Stage; list: DrillItem[]; run: number; fromLevel?: string | null }
  | { kind: 'result'; topic: GrammarTopic; stage: Stage; score: number; total: number; booked: ReturnType<GrammarBook['schedule']> | null; run: number; fromLevel?: string | null };

export function GrammarPanel({ book, route, setRoute }: {
  book: GrammarBook;
  route: GrammarRoute;
  setRoute: (r: GrammarRoute) => void;
}) {
  useSyncExternalStore(book.subscribe, book.snapshotVersion, book.snapshotVersion);

  const start = (topic: GrammarTopic, stage: Stage) => {
    if (book.isKids()) {
      document.dispatchEvent(new CustomEvent('fluentify:grammar-kids', {
        detail:
          stage === 'exam'
            ? topic.exam_en || topic.title_en + ' exam'
            : topic.practice_en || topic.title_en + ' exercises',
      } as CustomEventInit));
      return;
    }
    const list = book.stageList(topic, stage);
    if (!list.length) return;
    setRoute({ kind: 'drill', topic, stage, list, run: Date.now(), fromLevel: topic.level || null });
  };

  const open = (t: GrammarTopic) =>
    setRoute({ kind: 'lesson', topic: t, fromLevel: t.level || null });
  const backFromLesson = (level: string | null | undefined) =>
    level ? setRoute({ kind: 'level', level }) : setRoute({ kind: 'shelf' });

  if (route.kind === 'level') {
    return (
      <LevelView
        book={book}
        level={route.level}
        onOpen={open}
        onStart={start}
        onBack={() => setRoute({ kind: 'shelf' })}
      />
    );
  }

  if (route.kind === 'lesson') {
    return (
      <>
        <div id="gdash" className="gdash-host">
          <DashboardCard book={book} onOpen={open} />
        </div>
        <LessonView
          book={book}
          topic={route.topic}
          onStart={(stage) => start(route.topic, stage)}
          onBack={() => backFromLesson(route.fromLevel ?? route.topic.level)}
        />
      </>
    );
  }

  if (route.kind === 'drill') {
    return (
      <DrillView
        key={route.run}
        book={book}
        topic={route.topic}
        stage={route.stage}
        list={route.list}
        onLesson={() => setRoute({ kind: 'lesson', topic: route.topic, fromLevel: route.fromLevel ?? route.topic.level ?? null })}
        onFinish={(score, firstOk, started) => {
          const booked = book.finishRun(route.topic, route.stage, score, route.list.length, firstOk, started);
          setRoute({ kind: 'result', topic: route.topic, stage: route.stage, score, total: route.list.length, booked, run: Date.now(), fromLevel: route.fromLevel ?? route.topic.level ?? null });
        }}
      />
    );
  }

  if (route.kind === 'result') {
    return (
      <ResultView
        book={book}
        topic={route.topic}
        stage={route.stage}
        score={route.score}
        total={route.total}
        booked={route.booked}
        onLesson={() => setRoute({ kind: 'lesson', topic: route.topic, fromLevel: route.fromLevel ?? route.topic.level ?? null })}
        onAgain={() => start(route.topic, route.stage)}
        onExam={() => start(route.topic, 'exam')}
      />
    );
  }

  /* The shelf's first page: the bands. A search is the one thing that reads
     across them, so while the field has text the matched lessons are listed
     by band on one page, and the bands come back when it is cleared. Kids
     keep the flat list: their panel sends every tap to the chat. */
  const topics = book.topicList();
  const searching = !!book.search().trim();
  const shownCount = topics.filter((t) => book.shown(t)).length;
  const searchRows = () => {
    const groups = new Map<string, GrammarTopic[]>();
    for (const t of topics) {
      if (!book.shown(t)) continue;
      const lv = t.level || 'other';
      if (!groups.has(lv)) groups.set(lv, []);
      groups.get(lv)!.push(t);
    }
    return [...groups.keys()].sort().map((lv) => {
      const band = LEVEL_NAMES[lv];
      return (
        <div className="glevel" key={lv}>
          <div className="glevel-head">
            {lv + ' · '}
            <b>{band ? band[0] : lv}</b>
            {band ? <span className="fa">{band[1]}</span> : null}
            <span className="count">{groups.get(lv)!.length}</span>
          </div>
          <div className="gtopic">
            <LessonCards book={book} rows={groups.get(lv)!} level={lv} onOpen={open} onStart={start} />
          </div>
        </div>
      );
    });
  };
  return (
    <>
      <div id="gdash" className="gdash-host">
        <DashboardCard book={book} onOpen={open} />
      </div>
      <SearchCount book={book} shownCount={shownCount} totalCount={topics.length} />
      {searching || book.isKids()
        ? <div className="domains" id="gtopics">{searchRows()}</div>
        : <LevelsView book={book} onPick={(level) => setRoute({ kind: 'level', level })} />}
      <SearchEmpty book={book} />
    </>
  );
}
