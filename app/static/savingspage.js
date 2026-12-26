// Draws the savings: the sign on the week's cover, and the page with the pot, the numbers and a row for each day.
import { byId, el } from './dom.js';
import { dateName, dayName, rupees } from './format.js';
import { fill, t } from './i18n.js';
import { drawPot, sinceLastLook } from './pot.js';

const part = (name) => byId(`savings-${name}`);
// What the server's note about today becomes where there is room for only a few words.
const SHORT = {
  goal_slip_left: 'savings_left', goal_slip_over: 'savings_over', goal_slip_used_up: 'savings_safe', goal_slip_all_gone: 'savings_gone',
};

/** The one thing to know now: { state, amount, label }. amount is null where words are enough. */
export function inShort({ goal, note }) {
  if (!goal) return { state: 'none', amount: null, label: 'savings_offer' };
  if (goal.over || !note) return { state: 'over', amount: null, label: 'savings_ended' };
  return { state: 'running', amount: note.amounts.amount ?? null, label: SHORT[note.text] };
}

const fullness = ({ holds, saving }) => holds / saving;

/** On the week's cover, on the line of the total. */
export function drawSign(savings) {
  const sign = byId('sign');
  sign.hidden = !savings;
  if (!savings) return;
  const { amount, label } = inShort(savings);
  byId('sign-amount').textContent = amount === null ? '' : rupees(amount);
  byId('sign-label').textContent = t(label);
  drawPot(byId('sign-pot'), savings.goal ? fullness(savings.goal) : 0);
}

const fact = (label, amount) => el('div', { class: 'fact' }, el('dt', {}, label), el('dd', {}, rupees(amount)));

function drawFacts(goal) {
  const isOpen = goal && !goal.over;
  part('facts').replaceChildren(...(isOpen ? [
    fact(fill('savings_until', { date: dateName(goal.last) }), goal.until_end),
    goal.tomorrow === null ? null : fact(t('savings_tomorrow'), goal.tomorrow),
  ].filter(Boolean) : []));
}

function dayLine({ date, spent, share, kept }, today) {
  const isToday = date === today;
  const words = kept ? fill(isToday ? 'goal_slip_left' : 'savings_day_kept', { amount: rupees(isToday ? share - spent : share) })
    : fill('savings_day_over', { amount: rupees(Math.round((spent - share) * 100) / 100) });
  return el('li', { class: `saved-day ${kept ? 'kept' : 'over'}${isToday ? ' running' : ''}` },
    el('span', { class: 'saved-coin', 'aria-hidden': 'true' }),
    el('span', { class: 'entry-words' }, el('span', { class: 'item' }, dayName(date, today)), el('span', { class: 'category' }, words)),
    el('span', { class: 'amount' }, rupees(spent)));
}

/** isLooked: whether the page is in front of someone, who then sees what has come in since the last time. */
export function drawSavings(savings, today, isLooked) {
  const { goal } = savings;
  const { state, amount, label } = inShort(savings);
  byId('savings').dataset.state = state;
  part('label').textContent = state === 'running' ? t(label) : t('savings_title');
  part('total').textContent = amount === null ? '' : rupees(amount);
  part('total').style.setProperty('--digits', part('total').textContent.length);
  drawFacts(goal);
  // How it goes is in the numbers already while it runs.
  part('text').textContent = state === 'running' ? '' : savings.text;
  part('holds').textContent = goal ? rupees(goal.holds) : '';
  part('goal').textContent = goal ? fill('savings_goal', { amount: rupees(goal.saving) }) : '';
  part('box').hidden = !goal;
  part('why').hidden = state === 'over';
  byId('buy-open').hidden = state !== 'running';
  part('set').hidden = state === 'running';
  part('set-words').textContent = t(state === 'over' ? 'savings_again' : 'savings_set');
  part('change').hidden = state !== 'running';
  part('remove').hidden = !goal;
  part('days').hidden = !goal;
  part('list').replaceChildren(...(goal ? [...goal.days].reverse().map((day) => dayLine(day, today)) : []));
  const news = goal && isLooked
    ? sinceLastLook({ first: goal.first, part: fullness(goal), days: goal.days.filter((day) => day.date < today) }) : null;
  drawPot(part('pot'), goal ? fullness(goal) : 0, news);
}

