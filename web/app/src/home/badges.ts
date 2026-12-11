/* ---- achievements ----
 * Every badge is a number this device already keeps, never a reward for
 * pressing a button: minutes studied, days in a row, words saved, and the band
 * the assessment last reported. A badge that cannot be reached by learning
 * would be decoration.
 *
 * They used to live on the account page, under the daily goal. They are a
 * record of work, not a setting, so they belong on Home beside the week they
 * are counted from. The list and its drawing moved here whole; the account
 * page no longer keeps a copy.
 */

export interface Badge {
  icon: string;
  en: string;
  fa: string;
  got: number;
  goal: number;
  time?: boolean;
}

const ICONS: Record<string, string> = {
  seed: '<path d="M12 20.4V10"/><path d="M12 10C9.2 10 7 8.2 6.4 5.4 9.2 5 11.4 6.8 12 10Z"/><path d="M12 12.6c2.8 0 5-1.8 5.6-4.6-2.8.4-5 2.2-5.6 4.6Z"/>',
  clock: '<circle cx="12" cy="12" r="8.4"/><path d="M12 7.6V12l3 1.9"/>',
  moon: '<path d="M20 14.2A8.2 8.2 0 0 1 9.8 4a8.4 8.4 0 1 0 10.2 10.2Z"/>',
  flame: '<path d="M12 3.6c3.2 2.9 4.9 5.4 4.9 8.1a4.9 4.9 0 0 1-9.8 0c0-1.6.6-3.1 1.9-4.6.3 1.2.8 2 1.6 2.4.5-1.9.9-3.8 1.4-5.9Z"/>',
  flag: '<path d="M6.6 20V4.6"/><path d="M6.6 5.4c3.9-1.9 7 1.9 10.8 0v6.9c-3.8 1.9-6.9-1.9-10.8 0Z"/>',
  book: '<path d="M4.6 5.8c2.7-.8 5-.3 7.4 1.1 2.4-1.4 4.7-1.9 7.4-1.1v12c-2.7-.8-5-.3-7.4 1.1-2.4-1.4-4.7-1.9-7.4-1.1Z"/><path d="M12 6.9v12"/>',
  star: '<path d="M12 3.9l2.4 5 5.5.8-4 3.9 1 5.5-4.9-2.6-4.9 2.6 1-5.5-4-3.9 5.5-.8Z"/>',
  medal: '<circle cx="12" cy="14.4" r="4.5"/><path d="M8.7 3.8l1.9 4.8M15.3 3.8l-1.9 4.8"/>',
};

export function achievements(
  stats: {total: number; streak: number},
  words: number,
  band: string,
): Badge[] {
  const rank: Record<string, number> = {'Pre-A1': 0, A1: 1, A2: 2, B1: 3, B2: 4, C1: 5};
  return [
    {icon: 'seed', en: 'First five minutes', fa: 'نخستین پنج دقیقه', got: stats.total, goal: 300, time: true},
    {icon: 'clock', en: 'One hour studied', fa: 'یک ساعت مطالعه', got: stats.total, goal: 3600, time: true},
    {icon: 'moon', en: 'Five hours studied', fa: 'پنج ساعت مطالعه', got: stats.total, goal: 18000, time: true},
    {icon: 'flame', en: 'Three days running', fa: 'سه روز پیاپی', got: stats.streak, goal: 3},
    {icon: 'flag', en: 'A week of habit', fa: 'یک هفته پیوستگی', got: stats.streak, goal: 7},
    {icon: 'book', en: '25 words saved', fa: '۲۵ واژهٔ ذخیره‌شده', got: words, goal: 25},
    {icon: 'star', en: 'Level checked', fa: 'سنجش سطح', got: band ? 1 : 0, goal: 1},
    {icon: 'medal', en: 'Reached B1', fa: 'رسیدن به B1', got: rank[band] || 0, goal: 3},
  ];
}

export function badgeHTML(a: Badge, minutes: (sec: number) => string): string {
  const done = a.got >= a.goal;
  const got = Math.min(a.got, a.goal);
  const pct = Math.max(0, Math.min(100, Math.round((got / a.goal) * 100)));
  const now = a.time ? minutes(got) : String(got);
  const goal = a.time ? minutes(a.goal) : String(a.goal);
  const foot = done
    ? '<span class="hbadge-done">Earned</span>'
    : '<span class="hbadge-bar"><i style="width:' + pct + '%"></i></span>' +
      '<span class="hbadge-pct">' + now + ' / ' + goal + '</span>';
  return '<div class="hbadge' + (done ? ' on' : '') + '">' +
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" ' +
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (ICONS[a.icon] || '') + '</svg>' +
    '<div><b>' + a.en + '</b><small lang="fa" dir="rtl">' + a.fa + '</small>' + foot + '</div></div>';
}
