// A price never becomes an expense here. Only the ordinary form knows how to save it.
import { send } from './api.js';
import { readOut, stopVoice, unlock } from './buyvoice.js';
import { byId } from './dom.js';
import { readAmount, rupees } from './format.js';
import { fill, t } from './i18n.js';
import { waitAt } from './loader.js';
import { closeSheet, openSheet } from './sheets.js';

const part = (name) => byId(`buy-${name}`);
const amount = (value) => value === null ? '—' : rupees(value);

function compare({ now, after, price, takes, text }, thing) {
  part('summary').textContent = [thing, rupees(price)].filter(Boolean).join(' · ');
  for (const row of ['today', 'tomorrow', 'goal']) {
    part(`now-${row}`).textContent = amount(now[row]);
    part(`after-${row}`).textContent = amount(after[row]);
  }
  part('after-goal').dataset.changed = String(takes > 0);
  part('takes').hidden = !takes;
  part('takes').textContent = takes ? fill('buy_takes', { amount: rupees(takes) }) : '';
  // The server includes advice only when it belongs here.
  part('answer').textContent = text;
  part('form').hidden = true;
  part('result').hidden = false;
  part('summary').focus();
}

function inputs(error = '') {
  part('result').hidden = true;
  part('form').hidden = false;
  part('error').textContent = error ? t(error) : '';
  part('price').setAttribute('aria-invalid', String(error === 'goal_ask_price'));
}

function cancel(state) {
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
  inputs();
  openSheet('buy-sheet');
}

function submit(state, event) {
  event.preventDefault();
  if (state.pending) return;
  const price = readAmount(part('price').value);
  if (!price) return retry(state, 'goal_ask_price');
  const thing = part('thing').value.trim();
  unlock();
  inputs();
  const order = thing ? { amount: price, thing } : { amount: price };
  if (state.spoken?.thing === thing && state.spoken?.category) order.category = state.spoken.category;
  check(state, order);
}

function present(state, order, answer, buying) {
  if (!answer.now || !answer.after) {
    close(state);
    state.refresh();
    return;
  }
  if (buying && answer.id === state.shown?.id) {
    close(state);
    state.onBought(order);
    return;
  }
  state.shown = { order, id: answer.id };
  compare(answer, order.thing);
  readOut(order, answer, () => update(state, order));
}

async function check(state, order, buying = false) {
  const pending = { order, end: waitAt(part(buying ? 'bought' : 'check')) };
  state.pending = pending;
  const current = () => state.pending === pending && part('sheet').open;
  try {
    const answer = await send('/goal/check', { method: 'POST', json: order });
    if (!current()) return;
    if (answer.now && (answer.today !== state.day || answer.language !== state.language)) {
      // The refresh calls redraw with the new day and language. Keep the pending price for it.
      stopVoice();
      inputs();
      await state.refresh();
      if (current()) retry(state, 'savings_failed');
    } else present(state, order, answer, buying);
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
  const { today, language, entries, savings } = week;
  const version = JSON.stringify([today, language, entries, savings?.goal]);
  if (version === state.version) return;
  Object.assign(state, { version, day: today, language });
  if (!part('sheet').open) return;
  if (!savings?.note || savings.goal?.over) return close(state);
  const order = state.pending?.order ?? state.shown?.order;
  if (order) update(state, order);
}

export function createBuySheet({ refresh, onBought }) {
  const state = { refresh, onBought };
  const tap = (name, job) => part(name).addEventListener('click', job);
  tap('open', () => open(state));
  tap('another', () => retry(state));
  tap('later', () => close(state));
  tap('bought', () => {
    if (state.shown && !state.pending) check(state, state.shown.order, true);
  });
  part('form').addEventListener('submit', (event) => submit(state, event));
  part('form').addEventListener('input', () => { cancel(state); inputs(); });
  part('sheet').addEventListener('close', () => { if (!part('sheet').open) cancel(state); });
  function ask(order) {
    if (part('sheet').open || document.querySelector('dialog[open]')) return false;
    open(state);
    state.spoken = order;
    part('price').value = String(order.amount);
    part('thing').value = order.thing ?? '';
    check(state, order);
    return true;
  }
  return { ask, redraw: (week) => redraw(state, week) };
}
