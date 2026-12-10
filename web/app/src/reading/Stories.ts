/* ---- mini stories (#stpanel / #stbody), in TypeScript --------------------
 * The Python-owned Stories module, moved whole: the shelf, one story with
 * its Persian under every sentence, the words and structures worth
 * keeping, and the four question sets with their marking. It keeps its
 * public shape (mount, load, openLevel, openStory, catalog, progress) for
 * Home and the level check, and its storage (fluentify.stories.v1 and
 * fluentify.story.prefs). The JSON door, the panel switcher, the header
 * search wiring and the Grammar bridge arrive through the reading ports.
 */
import { fa, faP, h, ripple, skeleton } from './dom';
import type { ReadingPorts, StoriesDoc, Story, StoryBlank, StoryCatalogRow, StoryMcq, StoryOpen, StoryProgress, StoryQuestions, StoryState, StoryTf } from './types';

export interface StoriesApi {
  mount(): Promise<void>;
  load(): Promise<StoriesDoc>;
  openLevel(level: string): void;
  openStory(id: string): boolean;
  catalog(): StoryCatalogRow[];
  progress(id: string): StoryProgress;
}

export function createStories(ports: ReadingPorts): StoriesApi {

const body = (): HTMLElement => document.getElementById('stbody') as HTMLElement;
const docOr = (): StoriesDoc => doc as StoriesDoc;
const KEY = 'fluentify.stories.v1';
const GROUPS = ['mcq', 'truefalse', 'blanks'] as const;
const LETTERS = ['A', 'B', 'C', 'D'] as const;


let doc: StoriesDoc | null = null;
let pending: Promise<StoriesDoc> | null = null;
let view = 'list';
let filter = 'all';
let openId: string | null = null;
let showFa = true;
let query = '';

/* Reading preferences outlive the panel, and the story: someone who turns
   the Persian off to test themselves wants it off in the next story too. */
const PREFS = 'fluentify.story.prefs';
const readPrefs = () => {
  try { return JSON.parse(localStorage.getItem(PREFS) || '{}'); }
  catch (e) { return {}; }
};
const savePrefs = () => {
  try { localStorage.setItem(PREFS, JSON.stringify({fa: showFa, zoom})); }
  catch (e) { /* full or private */ }
};
const firstPrefs = readPrefs();
showFa = firstPrefs.fa !== false;
let zoom = [0.9, 1, 1.15, 1.3].includes(firstPrefs.zoom) ? firstPrefs.zoom : 1;
const ZOOMS = [0.9, 1, 1.15, 1.3];

const read = (): Record<string, StoryState> => {
  try { return JSON.parse(localStorage.getItem(KEY) || '{}'); }
  catch (e) { return {}; }
};
const write = (all: Record<string, StoryState>) => {
  try { localStorage.setItem(KEY, JSON.stringify(all)); } catch (e) { /* full or private */ }
};
const st = (id: string): StoryState => read()[id] || {};
const patch = (id: string, fn: (one: StoryState) => void) => {
  const all = read();
  const one = all[id] || (all[id] = {});
  fn(one);
  write(all);
};

/* How many of the three markable sets have been checked for a story. */
const marked = (id: string) => {
  const one = st(id);
  return GROUPS.filter((g) => one.checked && one.checked[g]).length;
};
const rightOf = (id: string) =>
  Object.values(st(id).score || {}).reduce((a: number, b: number) => a + b, 0);

const tidy = (x: string) => String(x).toLowerCase()
  .replace(/[.,!?;:'"\u00ab\u00bb()\u2019]/g, ' ')
  .replace(/\s+/g, ' ').trim();

function levelOf(id: string): { en: string; fa: string } {
  const lv = (doc?.levels || []).find((l) => l.id === id);
  return lv ? lv.name : {en: id, fa: id};
}

/* One press, one ring from where the finger landed. It is the only feedback
   a card needs, and it is skipped for anyone who asked their system for
   less motion. */

/* --------------------------------------------------------------- the list - */
function renderList() {
  const wrap = body();
  wrap.replaceChildren();
  wrap.classList.remove('hidefa');
  wrap.style.removeProperty('--stzoom');
  view = 'list';

  const total = docOr().stories.length;
  const finished = docOr().stories.filter((s: Story) => marked(s.id) === GROUPS.length).length;
  const started = docOr().stories.filter((s: Story) => marked(s.id) > 0).length;

  wrap.append(h('div', {class: 'rdintro'},
    h('p', {}, 'An English story at your level, the Persian beside every '
      + 'sentence, then the words, the grammar and the questions that make '
      + 'it stick.'),
    faP('یک داستان انگلیسی در سطح خودت، فارسی زیر هر جمله، و بعد واژه‌ها، '
      + 'گرامر و پرسش‌ها.')));

  /* how far the shelf has got - finished is the number that matters */
  wrap.append(h('div', {class: 'stprog'},
    h('div', {class: 'stprogbar'},
      h('i', {style: 'width:' + Math.round(finished * 100 / total) + '%'})),
    h('div', {class: 'stprogline'},
      h('b', {}, finished + ' of ' + total + ' finished'),
      h('span', {}, finished === total ? 'the whole shelf'
        : started > finished ? started - finished + ' started'
        : started ? started + ' started' : 'nothing started yet'))));

  const search = h('input', {
    type: 'search', class: 'stsearch', value: query,
    placeholder: 'Search a title or a subject',
    'aria-label': 'Search the stories',
  });
  search.addEventListener('input', () => { query = (search as HTMLInputElement).value.trim(); paint(); });
  /* In the panel header, beside the exit button: one row of find-and-leave
     for the shelf, instead of a second header drawn under the first. */
  const tools = document.querySelector('#stpanel .ptools');
  const row = h('div', {class: 'psearch stsearchrow'}, search);
  if (tools) {
    const old = tools.querySelector('.psearch');
    if (old) old.remove();
    tools.insertBefore(row, tools.querySelector('.pclose'));
    ports.wireSearch?.(row);
  } else {
    wrap.append(row);
  }

  const levels = h('div', {class: 'stlevels', role: 'tablist',
    'aria-label': 'Story level'});
  const rows: [string, string][] = [['all', 'All ' + total]];
  docOr().levels.forEach((lv) => {
    const n = docOr().stories.filter((s: Story) => s.level === lv.id).length;
    if (n) rows.push([lv.id, lv.name.en + ' · ' + n]);
  });
  rows.forEach(([id, label]: [string, string]) => {
    const b = h('button', {
      type: 'button', role: 'tab', class: 'stlv' + (filter === id ? ' on' : ''),
      'aria-selected': filter === id ? 'true' : 'false',
      onclick: () => {
        filter = id;
        [...levels.children].forEach((x) => {
          x.classList.toggle('on', x === b);
          x.setAttribute('aria-selected', x === b ? 'true' : 'false');
        });
        paint();
      },
    }, label);
    levels.append(b);
  });
  wrap.append(levels);

  const note = h('p', {class: 'stcount'});
  const cards = h('div', {class: 'stcards'});
  wrap.append(note, cards);

  const needle = () => tidy(query);
  const matches = (s: Story) => {
    if (filter !== 'all' && s.level !== filter) return false;
    const q = needle();
    if (!q) return true;
    return tidy([s.title.en, s.title.fa, s.blurb.en, s.blurb.fa, s.id].join(' '))
      .includes(q);
  };

  /* A card is a div with the button role rather than a <button>, because it
     holds its own ghost "Read" affordance. Enter and Space still work, and
     the ripple answers the pointer. */
  function storyCard(s: Story, i: number) {
    const c = marked(s.id);
    const done = c === GROUPS.length;
    const checked = st(s.id).checked || {};
    const dots = h('span', {class: 'stdots', 'aria-hidden': 'true'});
    GROUPS.forEach((g) => dots.append(h('i', {class: checked[g] ? 'on' : ''})));
    const go = () => open(s.id);
    const card = h('div', {
      class: 'stcard lv-' + s.level,
      role: 'button', tabindex: '0',
      'aria-label': s.title.en + ' — ' + levelOf(s.level).en + ', '
        + s.words + ' words, ' + s.minutes + ' minutes',
    },
      h('span', {class: 'stnum', 'aria-hidden': 'true'},
        done ? '✓' : String(i + 1)),
      h('span', {class: 'stmain'},
        h('span', {class: 'steyebrow'},
          h('span', {class: 'lvl'}, levelOf(s.level).en)),
        h('span', {class: 'sthead'},
          h('span', {class: 'stname'}, s.title.en),
          fa(s.title.fa, 'stbadge')),
        h('span', {class: 'stblurb'}, s.blurb.en),
        h('span', {class: 'stmeta'},
          h('span', {class: 'stfacts'},
            s.words + ' words · ' + s.minutes + ' min · '
            + s.sentences + ' sentences'),
          h('span', {class: 'ststate'}, dots,
            done ? ' finished'
                 : c ? ' ' + c + ' of 3 sets checked'
                     : ' not started'))),
      h('span', {class: 'stgo'}, 'Read', h('i', {'aria-hidden': 'true'}, '→')));
    /* The ring is drawn from the press, then the reader opens one beat
       later, so the feedback is actually seen instead of being replaced by
       the story page inside the same frame. */
    card.addEventListener('click', (ev) => {
      window.setTimeout(go, ripple(card, ev) ? 160 : 0);
    });
    card.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' || ev.key === ' ' || ev.key === 'Spacebar') {
        ev.preventDefault();
        window.setTimeout(go, ripple(card) ? 160 : 0);
      }
    });
    return card;
  }

  function paint() {
    const shown = docOr().stories.filter(matches);
    cards.replaceChildren();
    shown.forEach((s: Story, i: number) => cards.append(storyCard(s, i)));
    if (!shown.length) {
      cards.append(h('div', {class: 'stempty'},
        h('p', {}, 'No story has that word.'),
        faP('داستانی با این واژه پیدا نشد.')));
    }
    note.textContent = shown.length === total ? ''
      : shown.length + (shown.length === 1 ? ' story' : ' stories') +
        ' of ' + total;
    note.hidden = !note.textContent;
  }
  paint();

  const credit = h('p', {class: 'stcu'}, docOr().credit.en + ' ');
  credit.append(h('a', {href: docOr().credit.url, target: '_blank',
    rel: 'noopener'}, 'Source'));
  wrap.append(credit);
}

/* ------------------------------------------------------------- one story -- */
function renderStory(id: string) {
  const s = docOr().stories.find((x: Story) => x.id === id);
  const wrap = body();
  wrap.replaceChildren();
  if (!s) { renderList(); return; }
  view = id;
  openId = id;
  wrap.classList.toggle('hidefa', !showFa);
  const one = st(id);

  const back = h('button', {type: 'button', class: 'rdback',
    onclick: () => { view = 'list'; renderList(); }}, '‹ All stories');

  const applyZoom = () => wrap.style.setProperty('--stzoom', String(zoom));

  /* text size: four steps, kept between stories and across visits */
  const sizeStep = (label: string, delta: number, title: string) => h('button', {
    type: 'button', class: 'stsize', title, 'aria-label': title,
    onclick: () => {
      const at = ZOOMS.indexOf(zoom);
      const to = Math.min(ZOOMS.length - 1, Math.max(0, at + delta));
      if (to === at) return;
      zoom = ZOOMS[to];
      applyZoom();
      savePrefs();
      (sizeA as HTMLButtonElement).disabled = to === 0;
      (sizeB as HTMLButtonElement).disabled = to === ZOOMS.length - 1;
    },
  }, label);
  const sizeA = sizeStep('A−', -1, 'Smaller text');
  const sizeB = sizeStep('A+', 1, 'Larger text');
  (sizeA as HTMLButtonElement).disabled = zoom === ZOOMS[0];
  (sizeB as HTMLButtonElement).disabled = zoom === ZOOMS[ZOOMS.length - 1];

  const toggle = h('button', {
    type: 'button', class: 'sttoggle',
    onclick: () => {
      showFa = !showFa;
      wrap.classList.toggle('hidefa', !showFa);
      toggle.textContent = showFa ? 'Hide the Persian' : 'Show the Persian';
      savePrefs();
    },
  }, showFa ? 'Hide the Persian' : 'Show the Persian');

  wrap.append(h('div', {class: 'stbar'}, back, h('span', {class: 'rdscore'})));
  wrap.append(h('div', {class: 'sttools'},
    h('span', {class: 'stsizegrp', role: 'group', 'aria-label': 'Text size'},
      sizeA, sizeB),
    toggle));

  wrap.append(h('div', {class: 'rdhero'},
    h('h4', {}, s.title.en, h('span', {class: 'lvl'}, levelOf(s.level).en)),
    faP(s.title.fa, 'rdhero-fa'),
    h('div', {class: 'rdherometa'},
      s.words + ' words · ' + s.minutes + ' min read · ' +
      s.chapters.length + ' chapter' + (s.chapters.length === 1 ? '' : 's') +
      ' · ' + s.counts.all + ' questions')));

  /* the story itself, sentence by sentence, with its Persian underneath */
  const story = h('div', {});
  s.chapters.forEach((ch) => {
    story.append(h('div', {class: 'stch'},
      h('span', {}, ch.title.en), fa(ch.title.fa)));
    ch.pairs.forEach((p, i) => {
      story.append(h('div', {class: 'sts'},
        h('span', {class: 'n', 'aria-hidden': 'true'}, String(i + 1)),
        h('span', {class: 'tx'},
          h('span', {class: 'en', dir: 'ltr', lang: 'en'}, p.en),
          fa(p.fa))));
    });
  });
  wrap.append(h('div', {class: 'rdsec'},
    h('div', {class: 'rdlabel'}, 'The story', fa('داستان')),
    story));
  applyZoom();

  /* vocabulary: the word, what it means, and the line it came from */
  const vocab = h('div', {});
  s.vocab.forEach((v) => {
    vocab.append(h('div', {class: 'stv'},
      h('div', {class: 'w'}, v.word, ' ', h('i', {}, v.pos)),
      h('div', {class: 'm'}, v.meaning.en,
        h('span', {class: 'fasep'}, ' \u00b7 '), fa(v.meaning.fa)),
      h('div', {class: 'ex'}, v.example),
      h('div', {class: 'ex fa', dir: 'rtl', lang: 'fa'}, v.exampleFa)));
  });
  wrap.append(h('div', {class: 'rdsec'},
    h('div', {class: 'rdlabel'}, 'Important words',
      fa('\u0648\u0627\u0698\u06af\u0627\u0646 \u0645\u0647\u0645')), vocab));

  const exprs = h('div', {});
  s.expressions.forEach((e) => {
    exprs.append(h('div', {class: 'stv'},
      h('div', {class: 'w'}, e.phrase),
      h('div', {class: 'm'}, e.meaning.en,
        h('span', {class: 'fasep'}, ' \u00b7 '), fa(e.meaning.fa)),
      h('div', {class: 'ex'}, e.example),
      h('div', {class: 'ex fa', dir: 'rtl', lang: 'fa'}, e.exampleFa)));
  });
  wrap.append(h('div', {class: 'rdsec'},
    h('div', {class: 'rdlabel'}, 'Useful expressions',
      fa('\u0639\u0628\u0627\u0631\u062a\u200c\u0647\u0627\u06cc \u06a9\u0627\u0631\u0628\u0631\u062f\u06cc')), exprs));

  const gram = h('div', {});
  s.grammar.forEach((g) => {
    const card = h('div', {class: 'stv'},
      h('div', {class: 'w'}, g.name.en, ' ', fa(g.name.fa)),
      h('div', {class: 'ex'}, g.example),
      h('div', {class: 'm'}, g.note.en),
      h('div', {class: 'm fa', dir: 'rtl', lang: 'fa'}, g.note.fa));
    /* The note is written for the story; the lesson is where the form is
       taught from the beginning. Only a note whose lesson the shelf really
       has says so - the rest are about the story's own words. */
    if (g.topic) {
      const ref = h('button', {type: 'button', class: 'stgref',
        title: 'Open the Grammar lesson for ' + g.name.en,
        onclick: async (ev: MouseEvent) => {
          const b = ev.currentTarget as HTMLButtonElement;
          if (b.disabled) return;
          b.disabled = true;
          const ok = ports.grammarReference ? await ports.grammarReference(g.topic as string) : false;
          if (!ok) {
            b.disabled = false;
            b.replaceChildren('That lesson is not on the shelf');
          }
        }},
        'Reference grammar ›', fa('\u06af\u0631\u0627\u0645\u0631 \u0645\u0631\u062c\u0639'));
      card.append(h('div', {class: 'stgrefline'}, ref));
    }
    gram.append(card);
  });
  wrap.append(h('div', {class: 'rdsec'},
    h('div', {class: 'rdlabel'}, 'Grammar in the story',
      fa('\u06af\u0631\u0627\u0645\u0631 \u062f\u0627\u0633\u062a\u0627\u0646')), gram));

  /* the questions, in the order a class would ask them */
  const order: [string, string, string, string][] = [
    ['mcq', 'Multiple choice', '\u0686\u0646\u062f\u06af\u0632\u06cc\u0646\u0647\u200c\u0627\u06cc',
     'one right answer each'],
    ['truefalse', 'True or false', '\u062f\u0631\u0633\u062a \u06cc\u0627 \u063a\u0644\u0637',
     'does the story say so?'],
    ['blanks', 'Fill in the blank', '\u062c\u0627\u06cc \u062e\u0627\u0644\u06cc',
     'a word from the story'],
    ['open', 'Think and write', '\u0641\u06a9\u0631 \u06a9\u0646 \u0648 \u0628\u0646\u0648\u06cc\u0633',
     'compare with a model answer'],
  ];

  order.forEach(([group, title, titleFa, sub]) => {
    const sec = h('div', {class: 'rdsec', 'data-g': group});
    sec.append(h('div', {class: 'rdqhead'},
      h('b', {}, title), fa(titleFa),
      h('span', {class: 'n'}, (group === 'open' ? 2 : (s.questions[group as keyof StoryQuestions] as unknown[]).length) +
        ' \u00b7 ' + sub)));
    const list = h('div', {class: 'rdq'});
    (s.questions[group as keyof StoryQuestions] as (StoryMcq|StoryTf|StoryBlank|StoryOpen)[]).forEach((item: StoryMcq|StoryTf|StoryBlank|StoryOpen, i: number) => {
      list.append(itemCard(s, item, group, i, one));
    });
    sec.append(list);
    if (GROUP_SCORE.includes(group)) {
      const btn = h('button', {type: 'button', class: 'rdgo ghost',
        'data-check': group, onclick: () => check(group)},
        'Check these answers');
      sec.append(h('div', {style: 'margin-top:9px'}, btn));
    }
    wrap.append(sec);
  });

  wrap.append(h('div', {class: 'rdresult', hidden: true}));
  const at = docOr().stories.indexOf(s);
  const prev = docOr().stories[at - 1];
  const next = docOr().stories[at + 1];
  const jump = (other: Story) => {
    view = other.id;
    renderStory(other.id);
    const panel = document.getElementById('stpanel');
    if (panel) panel.scrollTop = 0;
  };

  wrap.append(h('div', {class: 'rdfoot'},
    h('button', {type: 'button', class: 'rdgo ghost', onclick: () => {
      patch(id, (x) => {
        x.picks = {}; x.checked = {}; x.score = {}; x.open = {};
      });
      renderStory(id);
    }}, 'Reset this story'),
    h('button', {type: 'button', class: 'rdgo', onclick: () => { view = 'list'; renderList(); }},
      'All stories ›')));

  wrap.append(h('div', {class: 'stnext'},
    prev ? h('button', {type: 'button', class: 'stjump',
      onclick: (ev: MouseEvent) => window.setTimeout(() => jump(prev as Story), ripple(ev.currentTarget as HTMLElement, ev) ? 160 : 0)},
      h('span', {class: 'k'}, '‹ Previous'), h('b', {}, prev.title.en))
      : h('span', {}),
    next ? h('button', {type: 'button', class: 'stjump next',
      onclick: (ev: MouseEvent) => window.setTimeout(() => jump(next as Story), ripple(ev.currentTarget as HTMLElement, ev) ? 160 : 0)},
      h('span', {class: 'k'}, 'Next ›'), h('b', {}, next.title.en))
      : h('span', {})));

  refreshHead();
  if (one.checked) {
    GROUPS.forEach((g) => { if (one.checked?.[g]) setTimeout(() => check(g), 0); });
  }
}

const GROUP_SCORE = ['mcq', 'truefalse', 'blanks'];

/* One question card. Choices and true/false mark themselves as you go; the
   blank waits for the check button; the open question keeps what you wrote. */
function itemCard(s: Story, rawItem: StoryMcq | StoryTf | StoryBlank | StoryOpen, group: string, i: number, one: StoryState) {
  const item = rawItem as unknown as { q: { en: string; fa: string }; options: string[]; answer: number | boolean | string; why: { en: string; fa: string }; sentence: string; hint: { en: string; fa: string }; model: { en: string; fa: string }; tip: { en: string; fa: string } };
  const picks = one.picks || {};
  if (group === 'mcq') {
    const opts = h('div', {style: 'margin-top:6px'});
    item.options.forEach((opt, k) => {
      const b = h('button', {
        type: 'button',
        class: 'rdopt' + (picks['m' + i] === k ? ' on' : ''),
        onclick: () => {
          opts.querySelectorAll('.rdopt').forEach((x) => x.classList.remove('on'));
          b.classList.add('on');
          patch(s.id, (y) => {
            y.picks = y.picks || {};
            y.picks['m' + i] = k;
            if (y.checked) delete y.checked.mcq;
          });
          refreshHead();
        },
      }, h('span', {class: 'k'}, LETTERS[k]), ' ' + opt);
      opts.append(b);
    });
    return h('div', {class: 'rditem'},
      h('div', {class: 'rdstem'}, item.q.en),
      faP(item.q.fa, 'rdstem fa'), opts);
  }

  if (group === 'truefalse') {
    const row = h('div', {class: 'rdtf', style: 'margin-top:6px'});
    ([['True', true], ['False', false]] as [string, boolean][]).forEach(([label, val]) => {
      const b = h('button', {
        type: 'button',
        class: 'rdopt' + (picks['t' + i] === (val as boolean) ? ' on' : ''),
        onclick: () => {
          row.querySelectorAll('button').forEach((x) => x.classList.remove('on'));
          b.classList.add('on');
          patch(s.id, (y) => {
            y.picks = y.picks || {};
            y.picks['t' + i] = val as boolean;
            if (y.checked) delete y.checked.truefalse;
          });
          refreshHead();
        },
      }, label);
      row.append(b);
    });
    return h('div', {class: 'rditem'},
      h('div', {class: 'rdstem'}, item.q.en),
      faP(item.q.fa, 'rdstem fa'), row);
  }

  if (group === 'blanks') {
    const input = h('input', {
      type: 'text', class: 'rdblank', autocomplete: 'off',
      'aria-label': 'Missing word', value: picks['b' + i] || '',
    });
    input.addEventListener('input', () => {
      patch(s.id, (y) => {
        y.picks = y.picks || {};
        y.picks['b' + i] = (input as HTMLInputElement).value;
        if (y.checked) delete y.checked.blanks;
      });
      refreshHead();
    });
    return h('div', {class: 'rditem'},
      h('div', {class: 'rdstem'}, item.sentence.split('___')[0], input,
        item.sentence.split('___')[1] || ''),
      h('p', {class: 'rdnote'}, item.hint.en, ' ', fa(item.hint.fa)));
  }

  /* open-ended: a paragraph of your own, then the model to compare with */
  const area = h('textarea', {class: 'rdarea', rows: '4',
    placeholder: 'Write two or three sentences.',
    'aria-label': 'Your answer'});
  (area as HTMLTextAreaElement).value = ((one.open || {})['o' + i] as string) || '';
  area.addEventListener('input', () => {
    patch(s.id, (y) => {
      y.open = y.open || {};
      y.open['o' + i] = (area as HTMLTextAreaElement).value;
    });
  });
  const model = h('div', {class: 'rdmodel', hidden: true},
    h('div', {class: 'rdlabel'}, 'A model answer',
      fa('\u067e\u0627\u0633\u062e \u0646\u0645\u0648\u0646\u0647')),
    h('p', {}, item.model.en), faP(item.model.fa));
  const btn = h('button', {type: 'button', class: 'rdsumbtn',
    style: 'margin-top:6px',
    onclick: () => {
      model.hidden = !model.hidden;
      btn.textContent = model.hidden ? 'Show a model answer' : 'Hide the model answer';
    }}, 'Show a model answer');
  return h('div', {class: 'rditem'},
    h('div', {class: 'rdstem'}, item.q.en),
    faP(item.q.fa, 'rdstem fa'), area, btn, model,
    h('p', {class: 'rdnote'}, item.tip.en, ' ', fa(item.tip.fa)));
}

/* ---------------------------------------------------------------- marking - */
function check(group: string) {
  const s = docOr().stories.find((x: Story) => x.id === openId);
  if (!s) return;
  const sec = body().querySelector('[data-g="' + group + '"]');
  if (!sec) return;
  const items = [...sec.querySelectorAll('.rditem')];
  const picks = st(s.id).picks || {};
  let right = 0;

  items.forEach((card, i) => {
    const item = (s.questions[group as keyof StoryQuestions] as unknown[])[i] as { answer: number | boolean | string; why: { en: string; fa: string }; hint: { en: string; fa: string } };
    card.classList.remove('right', 'wrong');
    card.querySelectorAll('.right, .wrong').forEach((x) =>
      x.classList.remove('right', 'wrong'));
    const old = card.querySelector('.rdfb');
    if (old) old.remove();
    let ok = false;
    let fb;

    if (group === 'mcq') {
      const given = picks['m' + i];
      ok = given === item.answer;
      card.querySelectorAll('.rdopt').forEach((b, k) => {
        if (k === item.answer) b.classList.add('right');
        else if (k === given) b.classList.add('wrong');
      });
      fb = h('div', {class: 'rdfb'},
        h('span', {class: ok ? 'ok' : 'no'},
          ok ? '\u2713 Correct' : '\u2717 The answer is ' + LETTERS[item.answer as number] +
            (given === undefined ? '' : ' \u2014 you chose ' + LETTERS[given as number])),
        h('p', {}, item.why.en), faP(item.why.fa));
    } else if (group === 'truefalse') {
      const given = picks['t' + i];
      ok = given === item.answer;
      card.querySelectorAll('.rdtf button').forEach((b, k) => {
        const val = k === 0;
        if (val === item.answer) b.classList.add('right');
        else if (val === given) b.classList.add('wrong');
      });
      fb = h('div', {class: 'rdfb'},
        h('span', {class: ok ? 'ok' : 'no'},
          ok ? '\u2713 Correct' : '\u2717 ' + (item.answer ? 'True' : 'False')),
        h('p', {}, item.why.en), faP(item.why.fa));
    } else {
      const input = card.querySelector('.rdblank') as HTMLInputElement | null;
      const given = String(picks['b' + i] || '').trim();
      ok = tidy(given) === tidy(item.answer as string);
      input?.classList.add(ok ? 'right' : 'wrong');
      fb = h('div', {class: 'rdfb'},
        h('span', {class: ok ? 'ok' : 'no'},
          ok ? '\u2713 Correct' : '\u2717 The word in the story is "' +
            String(item.answer) + '"'),
        h('p', {}, item.hint.en), faP(item.hint.fa));
    }

    card.classList.add(ok ? 'right' : 'wrong');
    card.append(fb);
    if (ok) right++;
  });

  patch(s.id, (y) => {
    y.checked = y.checked || {};
    y.checked[group] = true;
    y.score = y.score || {};
    y.score[group] = right;
  });

  const btn = sec.querySelector('[data-check="' + group + '"]');
  if (btn) {
    btn.textContent = right + ' of ' + items.length + ' correct';
    btn.classList.remove('ghost');
  }
  refreshHead();
}

/* Badge and result box, recomputed from storage so they never disagree with
   what is marked on the page. */
function refreshHead() {
  const s = docOr().stories.find((x: Story) => x.id === openId);
  const badge = body() && body().querySelector('.rdscore');
  if (!s || !badge) return;
  const one = st(s.id);
  const sets = GROUPS.filter((g) => one.checked && one.checked[g]).length;
  const total = s.counts.mcq + s.counts.truefalse + s.counts.blanks;
  const right = rightOf(s.id);
  badge.textContent = sets
    ? right + ' of ' + total + ' right \u00b7 ' + sets + ' of 3 checked'
    : total + ' markable questions';

  const box = body().querySelector('.rdresult');
  if (!box) return;
  if (sets < GROUPS.length) { (box as HTMLElement).hidden = true; return; }
  (box as HTMLElement).hidden = false;
  const pct = Math.round(right * 100 / total);
  const head = pct >= 80
    ? ['Strong reading. ' + right + ' of ' + total + ' right (' + pct + '%)',
       '\u062e\u0648\u0627\u0646\u062f\u0646 \u0642\u0648\u06cc. ' + right +
       ' \u0627\u0632 ' + total + ' \u062f\u0631\u0633\u062a (' + pct + '\u066a)',
       'Reread only the sentences behind the ones you missed, then take the '
         + 'next story. You are reading, not guessing.',
       '\u0641\u0642\u0637 \u062c\u0645\u0644\u0647\u200c\u0647\u0627\u06cc\u06cc \u0631\u0627 '
         + '\u06a9\u0647 \u062c\u0648\u0627\u0628\u0634\u0627\u0646 \u0631\u0627 '
         + '\u0627\u0634\u062a\u0628\u0627\u0647 \u0632\u062f\u06cc '
         + '\u062f\u0648\u0628\u0627\u0631\u0647 \u0628\u062e\u0648\u0627\u0646\u060c '
         + '\u0628\u0639\u062f \u062f\u0627\u0633\u062a\u0627\u0646 \u0628\u0639\u062f\u06cc.']
    : pct >= 50
    ? ['Getting there. ' + right + ' of ' + total + ' right (' + pct + '%)',
       '\u0646\u0632\u062f\u06cc\u06a9 \u0634\u062f\u06cc. ' + right + ' \u0627\u0632 ' +
       total + ' \u062f\u0631\u0633\u062a (' + pct + '\u066a)',
       'Read the story once more with the Persian hidden. The lines you '
         + 'missed are the ones your eye skipped.',
       '\u062f\u0627\u0633\u062a\u0627\u0646 \u0631\u0627 \u06cc\u06a9 '
         + '\u0628\u0627\u0631 \u062f\u06cc\u06af\u0631 \u0628\u0627 '
         + '\u0641\u0627\u0631\u0633\u06cc \u067e\u0646\u0647\u0627\u0646 '
         + '\u0628\u062e\u0648\u0627\u0646\u061b \u062c\u0645\u0644\u0647\u200c\u0647\u0627\u06cc\u06cc '
         + '\u06a9\u0647 \u0627\u0634\u062a\u0628\u0627\u0647 \u0634\u062f\u06cc '
         + '\u0647\u0645\u0627\u0646\u200c\u0647\u0627\u06cc\u06cc \u0647\u0633\u062a\u0646\u062f '
         + '\u06a9\u0647 \u0686\u0634\u0645\u062a \u0627\u0632 \u0622\u0646\u200c\u0647\u0627 '
         + '\u067e\u0631\u06cc\u062f.']
    : ['A second pass will pay. ' + right + ' of ' + total + ' right (' +
       pct + '%)', '\u06cc\u06a9 \u062f\u0648\u0631 \u062f\u06cc\u06af\u0631 '
       + '\u0644\u0627\u0632\u0645 \u0627\u0633\u062a. ' + right + ' \u0627\u0632 ' +
       total + ' \u062f\u0631\u0633\u062a (' + pct + '\u066a)',
       'Show the Persian, read the English sentence by sentence until each '
         + 'one makes you nod, then answer again. The story is short.',
       '\u0641\u0627\u0631\u0633\u06cc \u0631\u0627 \u0646\u0634\u0627\u0646 '
         + '\u0628\u062f\u0647 \u0648 \u062c\u0645\u0644\u0647 \u0628\u0647 '
         + '\u062c\u0645\u0644\u0647 \u0628\u062e\u0648\u0627\u0646 \u062a\u0627 '
         + '\u0647\u0631 \u062c\u0645\u0644\u0647 \u0631\u0627 \u0628\u0641\u0647\u0645\u06cc\u060c '
         + '\u0628\u0639\u062f \u062f\u0648\u0628\u0627\u0631\u0647 '
         + '\u062c\u0648\u0627\u0628 \u0628\u062f\u0647.'];
  box.replaceChildren(
    h('b', {}, head[0] as string),
    h('div', {class: 'rdrows'},
      h('span', {}, 'Multiple choice ' + (one.score?.mcq ?? 0) + '/' + s.counts.mcq),
      h('span', {}, 'True or false ' + (one.score?.truefalse ?? 0) + '/' + s.counts.truefalse),
      h('span', {}, 'Fill in the blanks ' + (one.score?.blanks ?? 0) + '/' + s.counts.blanks)),
    h('p', {class: 'rdp'}, head[2] as string),
    faP(head[3] as string, 'rdp'));
}

function open(id: string) {
  renderStory(id);
  const panel = document.getElementById('stpanel');
  if (panel) panel.scrollTop = 0;
}

async function load() {
  if (doc) return doc;
  if (!pending) {
    pending = ports.json<StoriesDoc>('stories').then((d) => {
      doc = d;
      return d;
    });
  }
  return pending;
}

/* The shelf is empty for a moment on the first open, so the wait is drawn:
   a book whose page turns in three dimensions, a spinner and four shimmering
   slabs where the cards will land. */

async function mount() {
  const wrap = body();
  if (!wrap) return;
  if (wrap.dataset.ready) {
    if (doc) { view === 'list' ? renderList() : renderStory(view); }
    return;
  }
  wrap.replaceChildren(skeleton('Opening the stories', 'داستان‌ها باز می‌شوند…'));
  try {
    await load();
    wrap.dataset.ready = '1';
    view === 'list' ? renderList() : renderStory(view);
  } catch (e) {
    console.error('stories:', e);
    wrap.replaceChildren(h('div', {class: 'rderr'},
      'The stories could not be read. ',
      fa('\u062f\u0627\u0633\u062a\u0627\u0646\u200c\u0647\u0627 \u062e\u0648\u0627\u0646\u062f\u0647 \u0646\u0634\u062f.')));
  }
}

/* Escape is the one key a panel reader expects to work. */
document.addEventListener('keydown', (e) => {
  if (e.key !== 'Escape' || view === 'list') return;
  const panel = document.getElementById('stpanel');
  if (!panel || !panel.classList.contains('open')) return;
  view = 'list';
  renderList();
});

/* The level check sends a reader to the shelf at their band. This sets the
   same filter the chips set, then lets mount() draw the list, so the chips
   and the list cannot disagree about what is being shown. */
function openLevel(level: string) {
  filter = level || 'all';
  view = 'list';
  openId = null;
  if (doc) renderList();
}

/* Home reads the same shelf and the same marks: a story is started when
   any of its three question sets has been checked, finished when all three
   have. No progress is inferred from opening the page. */
function catalog() {
  if (!doc) return [];
  return docOr().stories.map((s: Story) => ({
    id: s.id, level: s.level, minutes: s.minutes || 0,
    title_en: (s.title || {}).en || '', title_fa: (s.title || {}).fa || '',
    blurb_en: (s.blurb || {}).en || '',
  }));
}
function progress(id: string) {
  const sets = marked(id);
  return {sets, total: GROUPS.length, started: sets > 0,
          finished: sets === GROUPS.length,
          right: rightOf(id)};
}
function openStory(id: string) {
  if (!doc || !doc.stories.some((s) => s.id === id)) return false;
  ports.openPanel('stpanel');
  open(id);
  return true;
}

  return { mount, load, openLevel, openStory, catalog, progress };
}
