/* Discover: the panel's first page and the pages it opens.
 *
 * One list of domains, in one place: the collections narrow that list, the
 * directory shows all of it by band, and a domain opens its dialogue, its
 * question and the door to its words. Nothing here keeps a second copy of the
 * shelf, and nothing fetches /api/vocabulary again.
 */
import { useMemo } from 'react';
import { book, useVocab, type From } from './store';
import { fold } from './ports';
import type { Dialogue, Domain } from './types';
import { Chips, DomainCard, Fa, PageHead, Quiz, SectionHead, WordChip } from './parts';
import { WordsPage, WordPage, ExamplesPage } from './Reader';
import { PracticeView, ProgressView, ReviewView } from './Tabs';

const TABS = [
  { id: 'discover', label: '\ud83e\udded Discover' },
  { id: 'review', label: '\ud83d\udd01 Review' },
  { id: 'practice', label: '\ud83c\udfaf Practice' },
  { id: 'progress', label: '\ud83d\udcca Progress' },
];

const ALL_FA = '\u0647\u0645\u0647\u0654 \u062f\u0633\u062a\u0647\u200c\u0647\u0627';

function dayIndex(): number {
  return Math.floor(Date.now() / 86400000);
}

/** The day's passage and the new words at the learner's band: the daily
 *  habit, kept at the end of the first page rather than as a way in. */
function Today() {
  const snap = useVocab();
  const band = snap.band;
  const passages = snap.use?.wild ?? [];
  const passage = passages.length ? passages[dayIndex() % passages.length] : null;
  const waiting = useMemo(
    () => book.newWordsAt(band, 5),
    [band, snap.version],
  );
  const waitingTotal = book.newWordsAt(band, 1000).length;

  return (
    <>
      {passage ? (
        <>
          <div className="rdlabel">{`Reading today \u00b7 ${passage.kind}`}</div>
          <div className="vlctx">
            <span className="vlkind">{passage.kind}</span>
            <b className="vltitle">{passage.title.en}</b>
            <p className="vltext">{passage.text}</p>
          </div>
          <Quiz
            prompt={passage.question}
            options={passage.options}
            answer={passage.answer}
            why={passage.why}
            onPick={(ok) => {
              if (ok) book.markWords(passage.words, 'recognize');
            }}
          />
          <PassageWords words={passage.words} />
        </>
      ) : null}

      {waiting.length ? (
        <>
          <div className="rdlabel">
            {`New words \u00b7 ${band}`}
            <Fa>{'\u0648\u0627\u0698\u0647\u200c\u0647\u0627\u06cc \u062a\u0627\u0632\u0647'}</Fa>
          </div>
          <div className="vlmeta">
            {`${waiting.length} of ${waitingTotal} words at this band still to meet`}
          </div>
          <div className="vlwords">
            {waiting.map((entry) => (
              <WordChip
                key={entry.w}
                en={entry.w}
                fa={entry.fa}
                onPick={() => book.openNamed(entry.w)}
              />
            ))}
          </div>
        </>
      ) : null}
    </>
  );
}

function PassageWords({ words }: { words: string[] }) {
  const pick = words
    .map((w) => book.entry(w))
    .filter((e): e is NonNullable<ReturnType<typeof book.entry>> => e !== null);
  if (!pick.length) return null;
  return (
    <div className="vlwords">
      {pick.map((entry) => (
        <WordChip key={entry.w} en={entry.w} fa={entry.fa} onPick={() => book.openNamed(entry.w)} />
      ))}
    </div>
  );
}

function HomePage() {
  const snap = useVocab();
  const collections = snap.use?.collections ?? [];
  const total = snap.domains.length || 70;
  return (
    <>
      <div className="vlsec">
        <SectionHead
          title="Collections"
          note={`${collections.length} groups \u00b7 every domain is in one`}
        />
        {collections.length ? (
          <div className="vlcolrow">
            {collections.map((col) => (
              <button
                key={col.id}
                type="button"
                className="vlcol"
                onClick={() => book.openCollection(col.id)}
              >
                <b>{col.en}</b>
                <Fa>{col.fa}</Fa>
                <span className="vlcolmeta">
                  {`${col.domains.length} domains \u00b7 ${col.levels.join(' ')}`}
                </span>
              </button>
            ))}
          </div>
        ) : (
          <p className="vlnote">The collections could not be read.</p>
        )}
      </div>
      <button type="button" className="vldomall" onClick={() => book.openAll()}>
        <b>All domains</b>
        <Fa>{ALL_FA}</Fa>
        <span className="vlmeta">{`${total} domains \u00b7 A1 \u2192 C2`}</span>
        <span className="vlmeta">Browse the whole directory without choosing a collection.</span>
      </button>
      <Today />
    </>
  );
}

function AllPage() {
  const snap = useVocab();
  const terms = fold(snap.search).split(' ').filter(Boolean);
  const bands = book.bands(book.filteredDomains());
  return (
    <>
      <PageHead
        en="All domains"
        fa={ALL_FA}
        meta="Every domain in the shelf, by level. Pick one to read its dialogue and its words."
      />
      <div className="vlbands">
        {bands.map(({ level, items }) => (
          <div className="vlsec" key={level}>
            <div className="rdlabel">{`${level} \u00b7 ${items.length} domains`}</div>
            <div className="vldgrid">
              {items.map((dom) => (
                <DomainCard
                  key={dom.id}
                  dom={dom}
                  hasDialogue={book.dialogueFor(dom.id) !== null}
                  onOpen={() => book.openDomain(dom, { kind: 'all' })}
                />
              ))}
            </div>
          </div>
        ))}
        {bands.length ? null : (
          <p className="vlnote">
            {terms.length ? 'No domain matches that search.' : 'Opening the directory\u2026'}
          </p>
        )}
      </div>
    </>
  );
}

function CollectionPage({ id }: { id: string }) {
  const snap = useVocab();
  const col = (snap.use?.collections ?? []).find((c) => c.id === id) ?? null;
  if (!col) {
    return <div className="vlnone">That collection is not in this copy of the word knowledge.</div>;
  }
  const byId = new Map(snap.domains.map((d) => [d.id, d]));
  const missing = col.domains.filter((domId) => !byId.has(domId));
  const shown = col.domains
    .map((domId) => byId.get(domId))
    .filter((d): d is Domain => d !== undefined);
  return (
    <>
      <PageHead
        en={col.en}
        fa={col.fa}
        meta={`${col.domains.length} domains \u00b7 ${col.levels.join(' ')}`}
      />
      <div className="vldgrid">
        {shown.map((dom) => (
          <DomainCard
            key={dom.id}
            dom={dom}
            hasDialogue={book.dialogueFor(dom.id) !== null}
            onOpen={() => book.openDomain(dom, { kind: 'collection', id: col.id })}
          />
        ))}
        {shown.length ? null : (
          <p className="vlnote">This collection names no domain that exists in the shelf.</p>
        )}
      </div>
      {missing.length ? (
        <p className="vlnote">{`Missing from the shelf: ${missing.join(', ')}`}</p>
      ) : null}
    </>
  );
}

/** The new words of a dialogue: the ones not met yet, or - once most have
 *  been met - the dialogue's own list, with the line above saying which. */
function DialogueWords({ dlg }: { dlg: Dialogue }) {
  const unmet = dlg.targets.filter((w) => book.stateOfWord(w) === 'new');
  const metMost = unmet.length < 3;
  const pool = metMost ? dlg.targets : unmet;
  const fresh = pool.slice(0, 12);
  const note = metMost
    ? (unmet.length
      ? `${dlg.targets.length - unmet.length} of these have already been met.`
      : 'Every word here has been met; reading them again keeps them.')
    : (pool.length > fresh.length
      ? `+${pool.length - fresh.length} more words still to meet.`
      : `+${pool.length - fresh.length} more words still to meet.`);
  return (
    <>
      <SectionHead
        n="3"
        title="New words"
        note={metMost
          ? `${dlg.targets.length} from this dialogue`
          : `${unmet.length}${unmet.length === 1 ? ' word still to meet' : ' words still to meet'}`}
      />
      <div className="vlwords">
        {fresh.map((w) => {
          const entry = book.entry(w);
          return (
            <WordChip key={w} en={w} fa={entry?.fa} onPick={() => book.openNamed(w)} />
          );
        })}
      </div>
      {metMost || pool.length > fresh.length ? <p className="vlnote">{note}</p> : null}
    </>
  );
}

function LessonPage({ dom, from }: { dom: Domain; from: From }) {
  const dlg = book.dialogueFor(dom.id);
  const words = dom.count ?? (dom.words ?? []).length;
  const back = from.kind === 'collection'
    ? (book.collection(from.id)?.en ?? 'Contents')
    : (from.kind === 'all' ? 'All domains' : 'Contents');
  return (
    <>
      <PageHead
        en={dom.title_en}
        fa={dom.title_fa}
        meta={`${dom.level ?? ''} \u00b7 ${words} words`}
      />
      <div className="vlsec">
        <SectionHead
          n="1"
          title="Dialogue"
          note={dlg ? `${dlg.level} \u00b7 ${dlg.roles.join(' \u00b7 ')}` : 'not available offline'}
        />
        {dlg ? (
          <>
            <p className="vlmeta">{dlg.scenario.en}</p>
            <Fa>{dlg.scenario.fa}</Fa>
            <div className="vldsheet">
              {dlg.lines.map((line, at) => (
                <div
                  className={'vldline' + (line.who === dlg.roles[0] ? ' a' : ' b')}
                  key={`${at}-${line.who}`}
                >
                  <b className="vlwho">{line.who}</b>
                  <p className="vldsay">{line.en}</p>
                </div>
              ))}
            </div>
            <div className="vlsec">
              <SectionHead n="2" title="Question about the dialogue" />
              <Quiz
                prompt={dlg.question.prompt}
                options={dlg.question.options}
                answer={dlg.question.answer}
                why={dlg.question.why}
                onPick={(ok) => {
                  if (ok) book.markWords(dlg.targets, 'recognize');
                }}
              />
              <div className="vlsec">
                <DialogueWords dlg={dlg} />
              </div>
            </div>
          </>
        ) : (
          <p className="vlnote">No dialogue is stored for this domain.</p>
        )}
      </div>
      <div className="vlsec">
        <SectionHead n="4" title="Words" note={`${words} in this domain`} />
        <button
          type="button"
          className="vlgo"
          onClick={() => book.openWords(dom, from)}
        >
          {`Open the ${words} words \u2192`}
        </button>
      </div>
      <button type="button" className="vlback" onClick={() => book.setRoute(from)}>
        {`\u2039 ${back}`}
      </button>
    </>
  );
}

/** The four shortcuts and the page under them. */
export function Discover() {
  const snap = useVocab();
  const route = snap.route;
  return (
    <>
      <div className="vlhead">
        <div className="vllead">
          <b>Words that stay</b>
          <span className="vlmeta">from first meeting to using it yourself</span>
        </div>
      </div>
      <Chips active={snap.view} items={TABS} onPick={(id) => book.choose(id as typeof snap.view)} />
      <div className="vlview">
        {snap.view === 'review' ? <ReviewView />
          : snap.view === 'practice' ? <PracticeView />
            : snap.view === 'progress' ? <ProgressView />
              : route.kind === 'all' ? <AllPage />
                : route.kind === 'collection' ? <CollectionPage id={route.id} />
                  : route.kind === 'lesson' ? <LessonPage dom={route.dom} from={route.from} />
                    : route.kind === 'words' ? <WordsPage dom={route.dom} from={route.from} />
                      : route.kind === 'word' ? <WordPage dom={route.dom} pair={route.pair} from={route.from} />
                        : route.kind === 'examples' ? <ExamplesPage dom={route.dom} pair={route.pair} from={route.from} />
                          : <HomePage />}
      </div>
    </>
  );
}

