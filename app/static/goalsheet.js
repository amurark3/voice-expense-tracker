// The sheet for the savings goal: the money there is, and how much of it to keep. It works without Sarvam.
import { removeGoal, setGoal } from './api.js';
import { byId, newId } from './dom.js';
import { dateName, readAmount, rupees } from './format.js';
import { fill, t } from './i18n.js';
import { during } from './loader.js';
import { closeSheet, openSheet } from './sheets.js';
import { goalPlan } from './sums.js';

const part = (name) => byId(`goal-${name}`);
const OWN_WORDS = { goal_too_big: 'err_goal_too_big', offline: 'err_offline', limit: 'err_limit', busy: 'err_busy', invalid: 'savings_check' };

/** onDone(result, text) after a change; onFailed(code) for what the sheet cannot explain by itself. */
export function createGoalSheet({ onDone, onFailed }) {
  let savings = null; // as the server sent it
  let today = null;
  let busy = false;
  let last = { sent: null, id: null };
  let complaint = null;

  const goal = () => (savings.goal?.over ? null : savings.goal);
  /** A running goal can get another amount to keep out of the same money. Everything else is a fresh start. */
  const isChange = () => Boolean(goal()) && part('only').checked;

  function read() {
    return { saving: readAmount(part('saving').value), money: isChange() ? goal().money : readAmount(part('money').value) };
  }

  function plan() {
    const { saving, money } = read();
    if (!saving || !money) return null;
    const running = isChange() ? { before: goal().spent - goal().today.spent, spentToday: goal().today.spent } : {};
    const until = isChange() ? goal().last : savings.until;
    return { until, ...goalPlan({ money, saving, until, today, ...running }) };
  }

  /** What it leaves, before anything is saved. */
  function preview() {
    const found = plan();
    const text = !found ? '' : found.daily
      ? fill('savings_preview', { spend: rupees(found.spend), daily: rupees(found.daily), date: dateName(found.until) })
      : t('err_goal_too_big');
    if (part('preview').textContent !== text) part('preview').textContent = text;
  }

  const sayComplaint = () => { part('error').textContent = complaint ? t(complaint) : ''; };

  function complain(key, wrong = []) {
    complaint = key;
    sayComplaint();
    for (const name of ['money', 'saving']) part(name).setAttribute('aria-invalid', String(wrong.includes(name)));
    if (wrong.length) part(wrong[0]).focus();
  }

  function drawWords() {
    const date = dateName(isChange() ? goal().last : savings.until);
    part('title').textContent = t(savings.goal?.over ? 'savings_again' : 'savings_title');
    part('money-label').textContent = fill('goal_ask_money', { date });
    part('saving-label').textContent = fill('goals_keep', { date });
    part('save').textContent = t(goal() && !isChange() ? 'savings_again' : 'save');
    part('kinds').hidden = !goal();
    part('money-row').hidden = isChange();
    preview();
    sayComplaint();
  }

  function open(latest, day) {
    savings = latest;
    today = day;
    last = { sent: null, id: null };
    const numbers = goal() ?? savings.again;
    part('only').checked = Boolean(goal());
    part('fresh').checked = !goal();
    part('money').value = numbers && !goal() ? String(numbers.money) : '';
    part('saving').value = String(goal()?.saving ?? (savings.suggested || numbers?.saving || ''));
    complain(null);
    drawWords();
    openSheet('goal-sheet');
  }

  /** After a change of language, or of the numbers behind it. What was typed stays. */
  function redraw(latest, day) {
    if (!byId('goal-sheet').open) return;
    savings = latest;
    today = day;
    if (!goal()) part('fresh').checked = true;
    drawWords();
  }

  /** The same thing sent again keeps its id, so that a retry never changes it twice. */
  async function run(sent, job, done) {
    if (last.sent !== sent) last = { sent, id: newId() };
    busy = true;
    try {
      const result = await job(last.id);
      if (byId('goal-sheet').open) closeSheet('goal-sheet');
      onDone(result, done);
    } catch (error) {
      complain(OWN_WORDS[error.code] ?? 'savings_failed');
      onFailed(error.code);
    } finally {
      busy = false;
    }
  }

  part('form').addEventListener('submit', (event) => {
    event.preventDefault();
    if (busy) return;
    const wanted = read();
    const wrong = ['money', 'saving'].filter((name) => !wanted[name]);
    if (wrong.length) return void complain('savings_check', wrong);
    const found = plan();
    if (!found.daily) return void complain('err_goal_too_big', ['saving']);
    complain(null);
    const fresh = !isChange();
    // goal_set is written to be read aloud, so its amounts come without the sign.
    const words = { saving: rupees(wanted.saving).slice(1), daily: rupees(found.daily).slice(1), date: dateName(found.until) };
    during(part('save'), run(JSON.stringify({ ...wanted, fresh }), (id) => setGoal({ ...wanted, fresh }, id), () => fill('goal_set', words)));
  });
  part('form').addEventListener('input', preview);
  for (const kind of ['only', 'fresh']) {
    part(kind).addEventListener('change', () => {
      complain(null);
      drawWords();
      if (kind === 'fresh') part('money').focus();
    });
  }

  /** tapped: the button, which shows that it is on its way. */
  const remove = (tapped) => { if (!busy) during(tapped, run('remove', removeGoal, () => t('goal_removed'))); };

  return { open, redraw, remove };
}
