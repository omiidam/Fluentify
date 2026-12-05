/* The pieces every vocabulary page is built from: the Persian line, the page
 * heading, the section label, the chip row, the three-choice question and the
 * two card shapes. Each one keeps the class names the stylesheet already
 * styles, so the panel looks the same while React owns the markup.
 */
import { useState, type ReactNode } from 'react';
import type { Domain } from './types';

export function Fa({ children }: { children: ReactNode }) {
  return <span className="fa" dir="rtl" lang="fa">{children}</span>;
}

export interface ChipItem {
  id: string;
  label: string;
}

export function Chips({ active, items, onPick }: {
  active: string;
  items: ChipItem[];
  onPick(id: string): void;
}) {
  return (
    <div className="vltabs" role="tablist">
      {items.map((item) => (
        <button
          key={item.id}
          type="button"
          className={'vltab' + (item.id === active ? ' on' : '')}
          aria-pressed={item.id === active}
          role="tab"
          onClick={() => onPick(item.id)}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}

export function SectionHead({ n, title, fa, note }: {
  n?: string;
  title: string;
  fa?: ReactNode;
  note?: ReactNode;
}) {
  return (
    <div className="vlsechead">
      {n ? <span className="vlnum">{n}</span> : null}
      <b>{title}</b>
      {fa ? <Fa>{fa}</Fa> : null}
      {note ? <span className="vlmeta">{note}</span> : null}
    </div>
  );
}

/** A page's heading: both languages, and one line of context. */
export function PageHead({ en, fa, meta }: { en: string; fa?: ReactNode; meta?: ReactNode }) {
  return (
    <div className="vlphead">
      <b className="vlptitle">{en}</b>
      {fa ? <Fa>{fa}</Fa> : null}
      {meta ? <span className="vlmeta vpagemeta">{meta}</span> : null}
    </div>
  );
}

/** The bar a word, its list or its examples opens under: one way back. */
export function Bar({ back, en, fa, meta, onBack }: {
  back: string;
  en: string;
  fa?: ReactNode;
  meta?: string;
  onBack(): void;
}) {
  return (
    <div className="stbar vbar">
      <button type="button" className="rdback vback" onClick={onBack}>{'\u2039 ' + back}</button>
      <div className="vhead">
        <b>{en}</b>
        {fa ? <Fa>{fa}</Fa> : null}
      </div>
      {meta ? <span className="vlevel">{meta}</span> : null}
    </div>
  );
}

/** A three-choice question. The answer is marked and the reason stays put. */
export function Quiz({ prompt, options, answer, why, onPick }: {
  prompt: string;
  options: string[];
  answer: number;
  why?: string;
  onPick(ok: boolean): void;
}) {
  const [picked, setPicked] = useState<number | null>(null);
  const done = picked !== null;
  return (
    <div className="vlquiz">
      {prompt ? <p className="vlq">{prompt}</p> : null}
      <div className="vlopts">
        {options.map((text, at) => (
          <button
            key={`${at}-${text}`}
            type="button"
            className={'vlopt' + (done && at === answer ? ' right' : '')
              + (done && at === picked && at !== answer ? ' wrong' : '')}
            disabled={done}
            onClick={() => {
              if (done) return;
              setPicked(at);
              onPick(at === answer);
            }}
          >
            {text}
          </button>
        ))}
      </div>
      {done && why ? <p className="vlwhy">{why}</p> : null}
    </div>
  );
}

/** A word as a chip: the English, and its Persian when there is one. */
export function WordChip({ en, fa, onPick }: {
  en: string;
  fa?: string;
  onPick?(): void;
}) {
  const inner = (
    <>
      <b>{en}</b>
      {fa ? <Fa>{fa}</Fa> : null}
    </>
  );
  if (!onPick) return <span className="vlword">{inner}</span>;
  return (
    <button type="button" className="vlword" onClick={onPick}>{inner}</button>
  );
}

/** A domain as a card, the same fields the shelf showed. */
export function DomainCard({ dom, hasDialogue, onOpen }: {
  dom: Domain;
  hasDialogue: boolean;
  onOpen(): void;
}) {
  const words = dom.count ?? (dom.words ?? []).length;
  return (
    <button type="button" className="vldom" data-dom={dom.id} onClick={onOpen}>
      <span className="vldomlv">{dom.level ?? ''}</span>
      <b className="vldomt">{dom.title_en}</b>
      {dom.title_fa ? <Fa>{dom.title_fa}</Fa> : null}
      <span className="vlmeta">
        {words + ' words' + (hasDialogue ? ' \u00b7 dialogue' : '')}
      </span>
    </button>
  );
}
