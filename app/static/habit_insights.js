// What the AI noticed and the server checked in the book. It comes after the page, and stays away when there is nothing.
import { send } from './api.js';
import { icon, el } from './dom.js';
import { action } from './goalpage.js';
import { box, digits, rupees, words } from './habit_charts.js';
import { fill, language, t } from './i18n.js';

const list = value => (Array.isArray(value) ? value : []);
const known = found => ({
  insights: list(found?.insights).filter(one => one?.title),
  swaps: list(found?.swaps).filter(one => one?.label && one.saves > 0),
});
const NOTHING = known(null);

/** What the answer depends on. A new expense or another language asks again. */
const keyOf = (data, today) => JSON.stringify([language(), Boolean(data.example), today, data.expenses, data.could_free,
  data.findings.map(f => [f.id, f.total])]);

/** onArrive() runs when there is something new to show. */
export function createInsights(onArrive) {
  let key = null;
  let found = NOTHING;
  let isNew = false;
  return {
    get found() { return found; },
    /** Whether the card has not been shown yet, so that it may unfold once. */
    fresh() {
      const first = isNew;
      isNew = false;
      return first;
    },
    async ask(data, today) {
      const wanted = keyOf(data, today);
      if (wanted === key) return;
      const isSamePage = key && JSON.parse(key).slice(0, 2).join() === JSON.parse(wanted).slice(0, 2).join();
      key = wanted;
      const had = isSamePage && found !== NOTHING;
      if (!isSamePage) found = NOTHING;
      const answer = await send('/habits/insights' + (data.example ? '?example=1&language=' + encodeURIComponent(language()) : ''))
        .then(known, () => NOTHING);
      if (wanted !== key) return;
      found = answer;
      isNew = !had && answer.insights.length > 0;
      if (had || answer.insights.length || answer.swaps.length) onArrive();
    },
    forget() { key = null; found = NOTHING; },
  };
}

/** The days it was seen on, in one line: 4, 16 and more of a month together, and then the next month. */
function daysOf(one) {
  const months = new Map();
  for (const day of [...list(one.days)].sort()) months.set(day.slice(0, 7), [...(months.get(day.slice(0, 7)) ?? []), Number(day.slice(8))]);
  return [...months].map(([month, days]) =>
    digits(fill('date_short', { day: days.join(', '), month: t(`month_${Number(month.slice(5))}`) }))).join(', ');
}

/** One thing that was noticed. It can be tried where one of the habits stands behind it, and is only told where none does. */
function item(one, i, data, jobs) {
  const at = data.findings.findIndex(f => f.id === one.finding && jobs.allowed(data, f));
  const go = at < 0 ? null : action('habit-insight-' + i, 'button primary', () => jobs.open(at), words('try'));
  go?.setAttribute('aria-label', words('try') + ': ' + one.title);
  const days = daysOf(one);
  return el('li', {}, el('h3', {}, one.title), el('p', {}, [one.fact, one.action].filter(Boolean).join(' ')),
    days ? el('small', {}, days) : null,
    box('habit-noticed-foot', one.saves > 0 ? el('strong', {}, words('monthly', { amount: rupees(one.saves) })) : null, go));
}

export function insightCard(found, data, jobs) {
  if (!found.insights.length) return null;
  return box('habit-unfold' + (jobs.insights.fresh() ? ' new' : ''), box('habit-card',
    el('p', { class: 'tag' }, icon('chat'), words('noticed')),
    el('ul', { class: 'habit-noticed' }, ...found.insights.map((one, i) => item(one, i, data, jobs)))));
}
