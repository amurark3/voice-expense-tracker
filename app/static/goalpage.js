import { byId, el, icon } from './dom.js';
import { dateName, dayName, rupees } from './format.js';
import { fill, t } from './i18n.js';

let serial = 0;
export const days = (from, to) => (Date.parse(to) - Date.parse(from)) / 86400000;
export const line = (style, ...items) => el('div', { class: style }, ...items);
const strong = text => el('strong', {}, text);
const small = text => el('small', {}, text);
const name = goal => el('bdi', { class: 'pot-name' }, goal.name);
const by = goal => goal.by ? fill('goals_by', { date: dateName(goal.by) }) : t('goals_undated');
export const target = goal => [rupees(goal.target), by(goal)].join(' ');

/** So much a month or a day. "About" is a round number: up to the next 50, so that it is never too little. */
const rounded = month => (month < 1000 ? Math.ceil(month) : Math.ceil(month / 50) * 50);
export const pace = (month, day) => fill('goals_pace', { month: rupees(rounded(month)), day: rupees(Math.ceil(day)) });
/** What a goal with a date takes in a month from now on. */
export const monthly = goal => rounded(Math.min(goal.left, goal.rate_day * 30));

export function action(id, style, job, ...items) {
  const node = el('button', { id, type: 'button', class: style }, ...items);
  node.addEventListener('click', () => job(node));
  return node;
}

export function pot(goal, before = null) {
  const svg = byId('goal-pot').content.firstElementChild.cloneNode(true);
  const clip = 'jar-' + ++serial;
  svg.querySelector('clipPath').id = clip;
  svg.querySelector('.inside').setAttribute('clip-path', 'url(#' + clip + ')');
  const level = saved => (1 - Math.min(1, saved / goal.target)) * 66 + 'px';
  // Nothing in it yet: no coins either.
  if (!goal.saved) svg.querySelector('.inside').remove();
  svg.style.setProperty('--fill', level(goal.saved));
  if (before != null && before < goal.saved) {
    svg.style.setProperty('--before', level(before));
    svg.dataset.drop = 'yes';
  }
  return svg;
}

/** Edit and Delete, for the top of whatever they belong to. bare: only the pictures, with the words for a screen reader. */
export function tools(goal, jobs, { ids, style, bare = false }) {
  const tool = (id, picture, word, job) => {
    const node = action(id, style, job, icon(picture), bare ? null : el('span', {}, t(word)));
    node.setAttribute('aria-label', t(word) + ': ' + goal.name);
    return node;
  };
  return line('goal-tools', tool(ids[0], 'edit', 'goals_edit', () => jobs.edit(goal)), tool(ids[1], 'bin', 'delete', () => jobs.remove(goal)));
}

function history(moves, today, undo) {
  const list = el('ul', { class: 'pot-moves' });
  for (const move of [...moves].sort((a, b) => b.day.localeCompare(a.day))) {
    const amount = (move.amount < 0 ? '− ' : '+ ') + rupees(Math.abs(move.amount));
    const date = dayName(move.day, today);
    const back = move.batch_id == null ? null : action('undo-' + move.id, 'pot-link',
      button => undo(move.batch_id, button), t('undo'));
    back?.setAttribute('aria-label', [t('undo'), amount, date].join(' '));
    list.append(el('li', { class: 'pot-ledger' }, strong(date), strong(amount), back));
  }
  return list;
}

export function progress(goal, today, before) {
  const left = goal.by && days(today, goal.by);
  const when = goal.state === 'reached' ? t('goals_reached') : left > 0
    ? fill(left === 1 ? 'goals_one_left' : 'goals_days', { count: left }) : goal.text || by(goal);
  return line('pot-pair pot-progress', pot(goal, before),
    line('', line('pot-sum', rupees(goal.saved)), goal.left > 0 ? small(fill('goals_to_go', { amount: rupees(goal.left) })) : null,
      strong(when), left > 0 && goal.state === 'late' ? small(goal.text) : null));
}

export function detail(goal, first, today, jobs) {
  const head = el('header', { class: 'cover' },
    action('goals-back', 'pot-link', jobs.open, '‹ ', t('goals_all')),
    line('goal-top', line('', el('h2', {}, name(goal)), el('p', {}, target(goal))),
      tools(goal, jobs, { ids: ['goals-edit', 'goals-remove'], style: 'button on-cover' })));
  const put = action('goals-put', 'button primary', () => jobs.move(goal, 'put'), t('goals_put'));
  const take = action('goals-take', 'button', () => jobs.move(goal, 'take'), t('goals_take'));
  take.disabled = !goal.saved;
  const page = line('pot-paper', progress(goal, today),
    line('pot-actions', goal.state === 'reached' ? action('goals-new', 'button primary', () => jobs.edit({}), t('goals_new')) : put, take),
    goal.moves.length ? el('h3', {}, t('goals_moves')) : null, history(goal.moves, today, jobs.undo),
    el('p', { class: 'pot-note' }, t('goals_note')),
    goal.id !== first && goal.state !== 'reached' ? action('goals-first', 'pot-link', b => jobs.first(goal, b), t('goals_first')) : null);
  return line('pot-main', head, page);
}
