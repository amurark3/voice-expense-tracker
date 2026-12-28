// A price never becomes an expense here. Only the ordinary form knows how to save it.
import { send } from './api.js';
import { createSlide } from './buyslide.js';
import { offer, readOut, stopVoice, unlock } from './buyvoice.js';
import { byId } from './dom.js';
import { dateName, grouped, readAmount, rupees } from './format.js';
import { nudge } from './habit_nudge.js';
import { fill, t } from './i18n.js';
import { waitAt } from './loader.js';
import { closeSheet, openSheet } from './sheets.js';

const REST = 350; // ms without a move before the next check
const part = (name) => byId(`buy-${name}`);

const percent = share => new Intl.NumberFormat('en-IN', { style: 'percent', maximumFractionDigits: 2 }).format(share / 100);

/** What it does to the goal, in one line, and the colour of it. The day of a trip or a wedding stays: there the money is short. */
function impact({ name, days, share, fixed, by, short }) {
  if (fixed && by && short != null) {
    return short > 0 ? ['red-card', fill('buy_short', { name, amount: rupees(short) })] : ['mint-card', fill('buy_on_time', { name })];
  }
  if (days != null) return ['red-card', fill(days === 1 ? 'goals_one_cost' : 'goals_cost', { count: days, name })];
  return ['', share != null ? fill('goals_share', { share: percent(share), name }) : ''];
}

function comparison(goal) {
  const [colour, text] = goal ? impact(goal) : ['', ''];
  const isSafe = colour === 'mint-card';
  part('card').className = `card ${colour}`.trim();
  part('impact').textContent = text;
  part('impact').hidden = !text;
  part('later').textContent = goal && !isSafe ? fill('goals_wait', { name: goal.name }) : t('buy_later');
  // The yellow button is what the answer speaks for.
  part('later').className = isSafe ? 'button' : 'button primary';
  part('bought').className = isSafe ? 'button primary' : 'button';
  part('summary').setAttribute('aria-describedby', goal ? 'buy-impact buy-answer' : 'buy-answer');
  part('dates').hidden = !(goal?.from && goal.to);
  part('from-label').textContent = goal ? goal.name + ' · ' + t('buy_now') : '';
  part('from').textContent = goal?.from ? dateName(goal.from) : '';
  part('to').textContent = goal?.to ? dateName(goal.to) : '';
}

const name = (thing, price) => [thing, rupees(price)].filter(Boolean).join(' · ');

/** The words make room for the answer. The slider stays, so that another price is one move away. */
function arrange(isDone) {
  part('form').dataset.done = String(isDone);
  part('summary').hidden = !isDone;
  part('result').hidden = !isDone;
  part('result').setAttribute('aria-busy', 'false');
}

function compare({ price, text, goal }, thing, isMoved) {
  comparison(goal);
  part('summary').textContent = name(thing, price);
  // The server includes advice only when it belongs here.
  part('answer').textContent = text;
  arrange(true);
  part('card').setAttribute('aria-live', isMoved ? 'polite' : 'off');
  if (!isMoved) part('summary').focus();
}

function inputs(error = '') {
  arrange(false);
  part('error').textContent = error ? t(error) : '';
  part('price').setAttribute('aria-invalid', String(error === 'goal_ask_price'));
}

function cancel(state) {
  clearTimeout(state.timer);
  state.pending?.end();
  state.pending = null;
  state.shown = null;
  stopVoice();
}

function retry(state, error = '') {
  cancel(state);
  inputs(error);
  part('price').focus();
  part('price').select();
}

function close(state) {
  cancel(state);
  closeSheet('buy-sheet');
}

function open(state) {
  cancel(state);
  state.spoken = null;
  part('price').value = '';
  part('thing').value = '';
  state.slide.follow();
  inputs();
  openSheet('buy-sheet');
}

function submit(state, event) {
  event.preventDefault();
  if (state.pending) return;
  const price = readAmount(part('price').value);
  if (!price) return retry(state, 'goal_ask_price');
  if (state.spoken) state.spoken.nudge = null;
  unlock();
  inputs();
  check(state, orderFor(state, price));
}

function orderFor(state, price) {
  const thing = part('thing').value.trim();
  const order = thing ? { amount: price, thing } : { amount: price };
  if (state.spoken?.thing === thing && state.spoken?.category) order.category = state.spoken.category;
  return order;
}

/** Another word or price. While an answer is shown the slider asks again by itself, once it has come to rest. */
function edited(state) {
  const isShown = !part('result').hidden;
  cancel(state);
  const price = readAmount(part('price').value);
  if (!isShown || !price) return inputs();
  const order = orderFor(state, price);
  part('summary').textContent = name(order.thing, price);
  part('result').setAttribute('aria-busy', 'true');
  state.timer = setTimeout(() => check(state, order, { isMoved: true }), REST);
}

function present(state, order, answer, { buying, isMoved }) {
  const impact = JSON.stringify(answer.goal ?? null);
  if (buying && answer.id === state.shown?.id && impact === state.shown.impact) {
    close(state);
    state.onBought(order);
    return;
  }
  state.shown = { order, id: answer.id, impact };
  compare(answer, order.thing, isMoved);
  document.querySelector('#buy-result .habit-nudge')?.remove();
  const hint = nudge(answer.nudge ?? state.spoken?.nudge, 'habit-buy-mute');
  if (hint) part('answer').closest('.card').after(hint);
  // A price that was only slid past is not read out by itself.
  (isMoved ? offer : readOut)(order, answer, () => update(state, order));
}

async function check(state, order, how = {}) {
  const pending = { order, end: how.isMoved ? () => {} : waitAt(part(how.buying ? 'bought' : 'check')) };
  state.pending = pending;
  const current = () => state.pending === pending && part('sheet').open;
  try {
    const answer = await send('/goal/check', { method: 'POST', json: order });
    if (!current()) return;
    if (answer.today !== state.day || answer.language !== state.language) {
      // The refresh calls redraw with the new day and language. Keep the pending price for it.
      stopVoice();
      inputs();
      await state.refresh();
      if (current()) retry(state, 'savings_failed');
    } else present(state, order, answer, how);
  } catch (error) {
    if (!current()) return;
    if (error.code === 'no_visitor') {
      close(state);
      state.refresh();
    } else retry(state, error.code === 'offline' ? 'err_offline' : 'savings_failed');
  } finally {
    if (state.pending === pending) {
      pending.end();
      state.pending = null;
    }
  }
}

function update(state, order) {
  cancel(state);
  inputs();
  check(state, order);
}

function redraw(state, week) {
  const { today, language, entries } = week;
  const version = JSON.stringify([today, language, entries, week.goals, week.habits]);
  if (version === state.version) return;
  Object.assign(state, { version, day: today, language });
  if (!part('sheet').open) return;
  const order = state.pending?.order ?? state.shown?.order;
  if (order) update(state, order);
}

export function createBuySheet({ refresh, onBought }) {
  const state = { refresh, onBought, slide: createSlide(part('slide'), part('price'), part('top')) };
  const tap = (name, job) => part(name).addEventListener('click', job);
  tap('another', () => retry(state));
  tap('later', () => close(state));
  tap('bought', () => {
    if (state.shown && !state.pending) check(state, state.shown.order, { buying: true });
  });
  part('form').addEventListener('submit', (event) => submit(state, event));
  part('form').addEventListener('input', () => edited(state));
  part('sheet').addEventListener('close', () => { if (!part('sheet').open) cancel(state); });
  function ask(order) {
    if (part('sheet').open || document.querySelector('dialog[open]')) return false;
    open(state);
    state.spoken = order;
    part('price').value = grouped(order.amount);
    part('thing').value = order.thing ?? '';
    state.slide.follow();
    const { nudge: hint, ...purchase } = order;
    check(state, purchase);
    return true;
  }
  return { ask, open: () => open(state), redraw: (week) => redraw(state, week) };
}
