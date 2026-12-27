// Beside the total of the week: the goal that comes first, or else what their habits could free.
import { byId, el } from './dom.js';
import { rupees } from './format.js';
import { pot } from './goalpage.js';
import { fill, t } from './i18n.js';

/** What it says and where it leads: { goal, amount, label, open }. */
export function inShort({ goals, habits }) {
  const goal = goals?.goals.find((one) => one.id === goals.first) ?? goals?.goals[0];
  if (goal) return { goal, amount: rupees(goal.saved), label: [fill('goals_of', { amount: rupees(goal.target) }), goal.name], open: 'goals' };
  if (habits?.could_free) {
    return { amount: fill('hpage_monthly', { amount: rupees(habits.could_free) }), label: [t('hpage_free')], open: 'habits' };
  }
  return { amount: '', label: [t('goals_question')], open: 'goals' };
}

export function createSign(open) {
  const sign = byId('sign');
  let shown = null;
  sign.addEventListener('click', () => open[shown.open](shown.goal));
  return (week) => {
    sign.hidden = !week.goals;
    if (!week.goals) return;
    shown = inShort(week);
    byId('sign-amount').textContent = shown.amount;
    sign.dataset.kind = shown.goal ? 'goal' : 'words';
    byId('sign-label').replaceChildren(...shown.label.flatMap((text, i) => [i ? ' · ' : null, el('bdi', {}, text)]).filter(Boolean));
    byId('sign-pot').replaceChildren(pot(shown.goal ?? { target: 1, saved: 0 }));
  };
}
