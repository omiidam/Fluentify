/* ==========================================================================
   THE PERSONALIZED STUDY PLAN
   The plan a learner is shown on Home, built from the level check they already
   took. It is not a curriculum and not a guess: every section offered is one
   that exists in the app and has measured evidence behind it.

   `server/intelligence/study_plan.py` is the same algorithm, written for the
   server and covered by tests; `tests/test_study_plan.py` runs both over the
   same profiles and fails if they disagree, because the plan must not depend
   on which copy of the app answered.

   The plan is one localStorage record, like the level result and the path, so
   it survives a relaunch, syncs with the account through the existing outbox,
   and works in the offline APK where no server exists at all.
   ========================================================================== */
const StudyPlan = (() => {
  'use strict';
  const KEY = 'fluentify.studyplan.v1';
  const BANDS = ['PRE', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
  const RANK = Object.fromEntries(BANDS.map((b, i) => [b, i]));

  /* The adult sections by the panel id the page already routes on. `tier` is
     how much English the section assumes: 0 is core practice, 1 adds connected
     text or production, 2 is for a learner who can already read at length. */
  const SECTIONS = [
    {id: 'gpanel', title: 'Grammar', skills: ['grammar'], tier: 0},
    {id: 'vpanel', title: 'Vocabulary', skills: ['vocabulary'], tier: 0},
    {id: 'rdpanel', title: 'Reading strategies', skills: ['reading'], tier: 0},
    {id: 'lpanel', title: 'Listening', skills: ['listening'], tier: 0},
    {id: 'dpanel', title: "Today's English", skills: ['vocabulary', 'listening'], tier: 0},
    {id: 'stpanel', title: 'Mini stories', skills: ['reading'], tier: 1},
    {id: 'fpanel', title: 'Sentences', skills: ['grammar', 'writing'], tier: 1},
    {id: 'phpanel', title: 'Sounds', skills: ['listening'], tier: 1},
    {id: 'bpanel', title: 'Books', skills: ['reading', 'vocabulary'], tier: 2},
    {id: 'pathpanel', title: 'Learning path', skills: [], tier: 0},
  ];
  const BY_ID = Object.fromEntries(SECTIONS.map((s) => [s.id, s]));
  const PATH_ID = 'pathpanel';

  /* Three sections at Pre-A1 and A1: enough to make a week, few enough to
     finish. The ceiling rises with the level because a B2 reader can hold more
     open at once - not because six is a number anyone chose for them. */
  const planSize = (rank) => (rank <= 1 ? 3 : rank === 2 ? 4 : rank <= 4 ? 5 : 6);
  /* Books open at B2; connected text and production open at A2. */
  const tierCeiling = (rank) => (rank <= 1 ? 0 : rank >= 4 ? 2 : 1);

  const normalizeBand = (band) => {
    if (band == null) return null;
    const text = String(band).trim().toUpperCase().replace(/[-_]/g, '');
    if (text === 'PRE' || text === 'PREA1') return 'PRE';
    return RANK[text] === undefined ? null : text;
  };

  /* How far behind this skill is, in a sortable number. Two bands behind the
     overall level is a bigger hole than a low share at that level, so the band
     carries the weight and the share breaks the tie. A skill at or above the
     overall band has no deficit: a learner is not behind in something they do
     as well as everything else. */
  function deficit(row, levelRank) {
    if (!row || typeof row !== 'object') return null;
    const band = normalizeBand(row.band);
    if (band === null) return null;
    const gap = Math.max(0, levelRank - RANK[band]);
    const share = typeof row.share === 'number' ? row.share : null;
    const short = share !== null && share < 100 ? 100 - share : 0;
    return gap * 2 + short / 50;
  }

  function scoreSections(result) {
    const level = normalizeBand(result && result.overall);
    if (level === null) return [];
    const levelRank = RANK[level];
    const ceiling = tierCeiling(levelRank);
    const skills = (result && result.skills) || {};
    const measured = {};
    Object.keys(skills).forEach((name) => {
      const value = deficit(skills[name], levelRank);
      if (value !== null) measured[name] = value;
    });
    const out = [];
    SECTIONS.forEach((section, order) => {
      if (section.id === PATH_ID || section.tier > ceiling) return;
      const behind = section.skills.filter((s) => s in measured).map((s) => measured[s]);
      if (!behind.length) return;
      out.push({section, score: Math.max.apply(null, behind), order});
    });
    out.sort((a, b) => (b.score - a.score) || (a.order - b.order));
    return out;
  }

  /* The ordered sections, or null when there is no level to order them by. */
  function assemble(result) {
    const level = normalizeBand(result && result.overall);
    if (level === null) return null;
    const size = planSize(RANK[level]);
    const chosen = scoreSections(result)
      .slice(0, Math.max(0, size - 1))
      .map((row) => row.section);
    /* The course is the spine of every plan: it already sits at the learner's
       CEFR level, so it closes the list for everybody. */
    chosen.push(BY_ID[PATH_ID]);
    return {
      v: 1,
      level,
      at: String((result && result.at) || ''),
      sections: chosen.map((s) => ({id: s.id, title: s.title})),
    };
  }

  function fingerprint(result) {
    const plan = assemble(result);
    if (!plan) return '';
    return [plan.level].concat(plan.sections.map((s) => s.id)).join('|');
  }

  function build(result) {
    const plan = assemble(result);
    if (!plan) return null;
    plan.fingerprint = fingerprint(result);
    return plan;
  }

  /* ---- storage ---------------------------------------------------------- */
  const read = () => {
    try {
      const raw = localStorage.getItem(KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (e) { return null; }
  };
  const write = (value) => {
    try { localStorage.setItem(KEY, JSON.stringify(value)); } catch (e) { /* private mode */ }
  };

  /* A saved plan checked against the registry: a section this build does not
     have is dropped rather than rendered, so an old plan cannot open a panel
     that no longer exists - and a plan with no section left is not a plan. */
  function coerce(raw) {
    if (!raw || typeof raw !== 'object') return null;
    const level = normalizeBand(raw.level);
    const seen = {};
    const sections = [];
    (Array.isArray(raw.sections) ? raw.sections : []).forEach((item) => {
      const known = item && BY_ID[item.id];
      if (!known || seen[known.id]) return;
      seen[known.id] = true;
      sections.push({id: known.id, title: known.title});
    });
    if (level === null || !sections.length) return null;
    return {
      v: 1, level, at: String(raw.at || ''), created: String(raw.created || ''),
      user: String(raw.user || ''), sections, fingerprint: String(raw.fingerprint || ''),
    };
  }

  /* The plan to show, and whether it had to be written. An untouched result
     keeps its saved plan and its creation date, so the date on the card means
     what it says; a new level, or the same level with different holes,
     replaces it. */
  function ensure(result, user) {
    const fresh = build(result);
    if (!fresh) return null;
    fresh.user = String(user || '');
    const saved = coerce(read());
    if (saved && saved.user === fresh.user && saved.fingerprint === fresh.fingerprint) {
      return saved;
    }
    fresh.created = new Date().toISOString();
    write(fresh);
    return fresh;
  }

  return {KEY, SECTIONS, build, fingerprint, ensure, current: () => coerce(read()),
          save: (plan) => write(plan), clear: () => { try { localStorage.removeItem(KEY); } catch (e) { /* private */ } }};
})();

/* The Node side of the parity test loads this file with require(); the page
   gets the same object as a global. */
if (typeof module !== 'undefined' && module.exports) module.exports = StudyPlan;
