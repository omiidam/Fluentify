/* ---- Today's English, as the panel draws it ---------------------------
 * Three cards - a word, an expression, a conversation - for the local date,
 * each folded to one line that is enough to decide whether to open it, and a
 * tick in every header so the day can be marked without opening anything.
 *
 * Everything in this panel is drawn here: the header, the three numbers, the
 * date, the bar, the three cards with their bodies, the footnote and the
 * switch. The page keeps the record and the calendar, and hands them over.
 */
import { useState, useSyncExternalStore, type ReactNode } from 'react';
import { ORDER, snapshot, subscribe, toggleDone, setHidden, type Snapshot } from './store';
import type { Entry, Example, Kind, Line, Turn } from './types';

const KIND_EN: Record<Kind, string> = {
  words: 'Word of the Day',
  expressions: 'Expression of the Day',
  conversations: 'Conversation of the Day',
};

const KIND_FA: Record<Kind, string> = {
  words: 'لغت امروز',
  expressions: 'عبارت امروز',
  conversations: 'مکالمه امروز',
};

const svg = (paths: ReactNode) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7}
       strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths}</svg>
);

const ICON: Record<Kind | 'today', ReactNode> = {
  today: svg(<><rect x="3.4" y="4.8" width="17.2" height="16" rx="2.4" />
    <path d="M3.4 9.6h17.2M8.2 3.2v3.2M15.8 3.2v3.2" /></>),
  words: svg(<><path d="M12 7.6C10.5 6.4 8.5 5.8 6 5.8H4.2v12.4H6c2.5 0 4.5.6 6 1.8" />
    <path d="M12 7.6c1.5-1.2 3.5-1.8 6-1.8h1.8v12.4H18c-2.5 0-4.5.6-6 1.8" /><path d="M12 7.6v12.4" /></>),
  /* solid blocks, not strokes: two outline quotes at 13px read as "55" */
  expressions: svg(<><path fill="currentColor" stroke="none"
    d="M6.4 9.6h4.4v3.9c0 2.4-1.6 4.3-4.4 5.1l-.7-1.6c1.5-.5 2.4-1.4 2.6-2.6H6.4z" />
    <path fill="currentColor" stroke="none"
      d="M14.8 9.6h4.4v3.9c0 2.4-1.6 4.3-4.4 5.1l-.7-1.6c1.5-.5 2.4-1.4 2.6-2.6h-1.9z" /></>),
  conversations: svg(<path d="M20.4 12.4c0 3.5-3.5 6.3-7.8 6.3-1 0-2-.1-2.9-.4l-4.1 1.5 1.2-3.4a5.8 5.8 0 0 1-1.9-4c0-3.5 3.5-6.3 7.7-6.3s7.8 2.8 7.8 6.3z" />),
};

const CHEVRON = (
  <svg viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth={1.9}
       strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M2.4 4.4 6 8l3.6-3.6" />
  </svg>
);

/** The Persian half of a line, as its own right-to-left run. */
function Fa({ text, className }: { text?: string; className?: string }) {
  if (!text) return null;
  return <div className={className || 'dfa'}>{text}</div>;
}

function Examples({ rows }: { rows?: Example[] }) {
  if (!rows || !rows.length) return null;
  return (
    <>
      <div className="dlabel">Examples — <bdi className="fa" lang="fa" dir="rtl">مثال‌ها</bdi></div>
      <div className="dex">
        {rows.map((ex, i) => (
          <div className="exrow" key={i}>
            <span className="n">{i + 1}</span>
            <div className="grow">
              <div className="dline">{ex.en}</div>
              <Fa text={ex.fa} className="dline fa" />
            </div>
          </div>
        ))}
      </div>
    </>
  );
}

function WordBody({ entry }: { entry: Entry }) {
  const def: Line = entry.def || {};
  const syn = entry.syn || [];
  const ant = entry.ant || [];
  return (
    <>
      {def.en || def.fa ? (
        <>
          <div className="dlabel">Meaning — <bdi className="fa" lang="fa" dir="rtl">معنی</bdi></div>
          <div className="dline">{def.en}</div>
          <Fa text={def.fa} className="dline fa" />
        </>
      ) : null}
      <Examples rows={entry.examples} />
      {syn.length || ant.length ? (
        <div className="dchips">
          {syn.length ? <span className="dchip"><b>Syn</b> {syn.join(' · ')}</span> : null}
          {ant.length ? <span className="dchip"><b>Ant</b> {ant.join(' · ')}</span> : null}
        </div>
      ) : null}
    </>
  );
}

function ExpressionBody({ entry }: { entry: Entry }) {
  const alt: Line = entry.alt || {};
  const blocks: { label: ReactNode; body: Line }[] = [
    { label: <>Means — <bdi className="fa" lang="fa" dir="rtl">یعنی</bdi></>, body: entry.use || {} },
    { label: <>When — <bdi className="fa" lang="fa" dir="rtl">کجا به کار می‌رود</bdi></>, body: entry.when || {} },
  ];
  return (
    <>
      {blocks.map((block, i) => (block.body.en || block.body.fa ? (
        <div key={i}>
          <div className="dlabel">{block.label}</div>
          <div className="dline">{block.body.en}</div>
          <Fa text={block.body.fa} className="dline fa" />
        </div>
      ) : null))}
      <Examples rows={entry.examples} />
      {alt.en ? (
        <>
          <div className="dlabel">Also say — <bdi className="fa" lang="fa" dir="rtl">این هم می‌شود</bdi></div>
          <div className="drow">
            <div className="grow">
              <div className="dline">“{alt.en}”</div>
              <Fa text={alt.fa} className="dline fa" />
            </div>
          </div>
        </>
      ) : null}
    </>
  );
}

function ConversationBody({ entry }: { entry: Entry }) {
  const setting: Line = entry.setting || {};
  const turns: Turn[] = entry.turns || [];
  const keys: Line[] = entry.key || [];
  const notes: Line[] = entry.notes || [];
  return (
    <>
      {setting.en ? (
        <>
          <div className="dline">{setting.en}</div>
          <Fa text={setting.fa} className="dline fa" />
        </>
      ) : null}
      <div className="dturns">
        {turns.map((turn, i) => (
          <div className={'dturn' + (i % 2 ? ' alt' : '')} key={i}>
            <div className="dwho">{turn.who}</div>
            <div className="dbubble">
              <div className="dline">{turn.en}</div>
              <Fa text={turn.fa} />
            </div>
          </div>
        ))}
      </div>
      {keys.length ? (
        <div className="dchips">
          {keys.map((key, i) => (
            <span className="dchip" key={i}>
              {key.en} — <bdi className="fa" lang="fa" dir="rtl">{key.fa}</bdi>
            </span>
          ))}
        </div>
      ) : null}
      {notes.map((note, i) => (
        <div key={i}>
          {note.en ? <div className="dnote">{note.en}</div> : null}
          <Fa text={note.fa} className="dnote dfa" />
        </div>
      ))}
    </>
  );
}

/** The one line of the item that says whether it is worth opening. */
function Lead({ kind, entry }: { kind: Kind; entry: Entry }) {
  if (kind === 'words') {
    return (
      <div className="dlead">
        <div className="dword">
          {entry.en}
          {entry.ipa ? <span className="dipa">{entry.ipa}</span> : null}
        </div>
        {entry.pos ? <div className="dpos">{entry.pos}</div> : null}
        <Fa text={entry.fa} />
      </div>
    );
  }
  if (kind === 'expressions') {
    return <div className="dlead"><div className="dquote">“{entry.en}”</div><Fa text={entry.fa} /></div>;
  }
  const topic: Line = entry.topic || {};
  return <div className="dlead"><div className="dquote">{topic.en}</div><Fa text={topic.fa} /></div>;
}

function Card({ kind, entry, done }: { kind: Kind; entry: Entry | null; done: boolean }) {
  const [open, setOpen] = useState(false);
  const [persian, setPersian] = useState(true);
  if (!entry) {
    return (
      <div className="dcard" data-kind={kind}>
        <div className="dtop">
          <span className="dico">{ICON[kind]}</span>
          <span className="dkind">{KIND_EN[kind]}<small dir="rtl" lang="fa">{KIND_FA[kind]}</small></span>
        </div>
        <div className="dnone">This item is missing from the catalog. / این مورد در کاتالوگ نیست.</div>
      </div>
    );
  }
  const body = kind === 'words' ? <WordBody entry={entry} />
    : kind === 'expressions' ? <ExpressionBody entry={entry} />
      : <ConversationBody entry={entry} />;
  return (
    <div className={'dcard' + (done ? ' done' : '') + (open ? ' open' : '') + (persian ? '' : ' persian-off')}
         data-kind={kind}>
      <div className="dtop">
        <span className="dico">{ICON[kind]}</span>
        <span className="dkind">{KIND_EN[kind]}<small dir="rtl" lang="fa">{KIND_FA[kind]}</small></span>
        <span className="spacer" />
        {kind === 'expressions' && entry.register ? <span className="dreg">{entry.register}</span> : null}
        {entry.level ? <span className="dlvl">{entry.level}</span> : null}
        <button type="button" className={'dtick' + (done ? ' on' : '')} data-done={entry.id}
                aria-pressed={done ? 'true' : 'false'} title="Mark as done — انجام دادم"
                aria-label="Mark as done" onClick={() => { toggleDone(entry.id); }}>✓</button>
        <button type="button" className="dmore" data-more="1" aria-expanded={open ? 'true' : 'false'}
                title="More — بیشتر" aria-label="Show more"
                onClick={() => { setOpen(!open); }}>{CHEVRON}</button>
      </div>
      <Lead kind={kind} entry={entry} />
      <div className="dbody">
        {body}
        {kind === 'conversations' ? (
          <div className="dtools">
            <button type="button" className="dbtn" data-persian="1"
                    aria-pressed={persian ? 'true' : 'false'}
                    onClick={() => { setPersian(!persian); }}>
              {persian
                ? <>Persian: on · <bdi className="fa" lang="fa" dir="rtl">فارسی: روشن</bdi></>
                : <>Persian: off · <bdi className="fa" lang="fa" dir="rtl">فارسی: خاموش</bdi></>}
            </button>
          </div>
        ) : null}
      </div>
    </div>
  );
}

function Facts({ snap }: { snap: Snapshot }) {
  const rows: [string, string, string][] = [
    [snap.done + ' / 3', 'met today', 'امروز'],
    [String(snap.streak), 'days in a row', 'پشت سر هم'],
    [String(snap.left), 'still to meet', 'باقی‌مانده'],
  ];
  return (
    <div className="dfacts">
      {rows.map(([n, en, fa]) => (
        <div key={en}>
          <b>{n}</b>
          <span>{en} · <span className="fa" dir="rtl" lang="fa">{fa}</span></span>
        </div>
      ))}
    </div>
  );
}

export function Today() {
  const snap = useSyncExternalStore(subscribe, snapshot);
  const pct = Math.round((snap.done / 3) * 100);
  return (
    <>
      <h3>Today&rsquo;s English — <bdi className="fa" lang="fa" dir="rtl">انگلیسی امروز</bdi></h3>
      <div className="dhead">
        <p className="dkick">
          <span className="dmark" aria-hidden="true">{ICON.today}</span>
          <span>Today · <bdi className="fa" lang="fa" dir="rtl">امروز</bdi></span>
        </p>
        <Facts snap={snap} />
      </div>
      <div className="dbar">
        <span className="ddate" id="ddate">{snap.label}</span>
        <div className="dtrack" role="progressbar" aria-label="Today's progress"
             aria-valuemin={0} aria-valuemax={3} aria-valuenow={snap.done} id="dtrack">
          <i id="dfill" style={{ width: pct + '%' }} />
        </div>
      </div>
      <div className="dcards" id="dcards">
        {!snap.ready ? (
          <div className="dcard">
            <div className="dnone">
              {snap.failed
                ? <>Today&rsquo;s English could not be loaded. Check the connection and open this panel again.<br />
                  <bdi className="fa" lang="fa" dir="rtl">درس امروز بارگذاری نشد — یک بار دیگر این بخش را باز کن.</bdi></>
                : <>Reading today&rsquo;s set…</>}
            </div>
          </div>
        ) : (
          ORDER.map((kind) => {
            const row = snap.rows.find((r) => r.kind === kind);
            return <Card key={kind} kind={kind} entry={row ? row.entry : null} done={!!row && row.done} />;
          })
        )}
      </div>
      <p className="dfoot">The same three are offered once a day in the chat. Switching that card off
        only stops the one in the conversation — this page always keeps today&rsquo;s set.</p>
      <div className="disk">
        <button type="button" className="dibtn" id="dcardtoggle"
                aria-pressed={snap.hidden ? 'false' : 'true'}
                onClick={() => { setHidden(!snap.hidden); }}>
          {snap.hidden
            ? <>Show today&rsquo;s English in the chat — <bdi className="fa" lang="fa" dir="rtl">نمایش کارت روزانه</bdi></>
            : <>Keep today&rsquo;s English out of the chat — <bdi className="fa" lang="fa" dir="rtl">پنهان کردن کارت روزانه</bdi></>}
        </button>
      </div>
    </>
  );
}
