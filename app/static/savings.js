// The savings goal: its sign on the week's cover, its own page, and its sheet. All numbers come with the week.
import { byId } from './dom.js';
import { createGoalSheet } from './goalsheet.js';
import { drawSavings, drawSign } from './savingspage.js';
import { addView, onView, takeStep, turnTo, view } from './views.js';

const NAME = 'savings';

/** onDone(result) after a change; onFailed(code); today() is the day in India. */
export function createSavings({ onDone, onFailed, today }) {
  let savings = null;
  const isOpen = () => view() === NAME;
  const sheet = createGoalSheet({
    onFailed,
    onDone: (result, words) => { if (result.batch_id) onDone({ ...result, answer: words() }); },
  });

  function draw(latest, goals = []) {
    const suggested = goals.filter(g => g.by).reduce((sum, g) => sum + Math.round((g.needs_month ?? 0) * 100), 0) / 100;
    savings = latest && { ...latest, suggested };
    drawSign(savings);
    if (!savings) return;
    if (isOpen()) drawSavings(savings, today(), true);
    sheet.redraw(savings, today());
  }

  function show() {
    if (!isOpen()) {
      turnTo(NAME);
      byId('savings-name').focus({ preventScroll: true });
    }
    window.scrollTo(0, 0);
    if (savings) drawSavings(savings, today(), true);
  }

  function open() {
    takeStep({ view: NAME });
    show();
  }

  const change = () => { if (savings) sheet.open(savings, today()); };

  addView(NAME, { isState: (state) => state?.view === NAME, show });
  onView((name) => { byId(NAME).hidden = name !== NAME; });
  byId('sign').addEventListener('click', open);
  for (const name of ['set', 'change']) byId(`savings-${name}`).addEventListener('click', change);
  byId('savings-remove').addEventListener('click', () => sheet.remove(byId('savings-remove')));

  return { draw, open };
}
