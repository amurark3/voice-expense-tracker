import { send } from './api.js';
import { byId, el, newId } from './dom.js';
import { categoryNode } from './labels.js';
import { dayName } from './format.js';
import { language, t } from './i18n.js';
import { answerFields, billFields, field, kinds, label, paise } from './money_fields.js';
import { outstanding, price } from './money_words.js';
import { closeSheet, openSheet } from './sheets.js';

const words = key => t(`money_${key}`);
let onDone;
let onDay;
let found;
let read;
let pending;
let busy = false;

function action(id, key, run) {
  const node = el('button', { type: 'button', class: 'button', id, 'data-key': id }, words(key));
  node.addEventListener('click', run);
  return node;
}

function quiet(id, key, run) {
  const node = action(id, key, run);
  node.className = 'money-link';
  return node;
}

function figure(amount) {
  const spoken = new Intl.NumberFormat(language() === 'od-IN' ? 'or-IN' : language(), {
    style: 'currency', currency: 'INR', currencyDisplay: 'name', minimumFractionDigits: 0, maximumFractionDigits: 2,
  }).format(Math.abs(amount) / 100);
  return el('strong', {}, el('span', { 'aria-hidden': 'true' }, price(amount)), el('span', { class: 'unseen' }, spoken));
}

/** What came in, what was spent and what stayed, once, and only when income is written down for this month. */
function report({ income, spent, stayed }) {
  const line = (key, amount) => el('div', { class: 'money-row' }, el('dt', {}, words(key)), el('dd', {}, figure(amount)));
  return el('dl', { class: 'money-report' }, line('in', income), line('out', spent), line(stayed < 0 ? 'short' : 'stayed', stayed));
}

function incomePart({ report: sums, receipts }, today) {
  return [
    sums && report(sums),
    receipts.length ? el('details', { id: 'money-receipts' }, el('summary', {}, words('receipts')),
      el('ul', {}, ...receipts.map(({ item, amount, day, kind }) => el('li', { class: 'money-row' }, el('bdi', {}, item),
        el('strong', {}, price(amount)), el('small', {}, dayName(day, today), ' · ', words(kind)))))) : null,
    quiet('money-add', 'add', () => open('income')),
  ];
}

function cardPart({ cards }, today) {
  if (!cards.length) return [quiet('money-bill', 'no_bills', () => open('bill'))];
  return [el('h3', {}, words('cards')), ...cards.map((card, i) => account(card, i, today)),
    el('div', { class: 'money-actions' }, action('money-bill', 'bill', () => open('bill')),
      action('money-payment', 'payment', () => open('payment')))];
}

function payments(rows, today) {
  return el('ul', {}, ...rows.map(p => el('li', { class: 'money-row' },
    dayName(p.date, today), el('strong', {}, price(p.amount)))));
}

function billLine(bill, today) {
  return el('div', { class: 'money-bill' },
    el('p', {}, words('issue'), ' · ', dayName(bill.date, today)),
    el('p', {}, words('due_total'), ' ', price(bill.amount)),
    bill.due ? el('p', {}, words('by'), ' ', dayName(bill.due, today)) : null,
    bill.payments.length ? el('h4', {}, words('paid')) : null, payments(bill.payments, today),
    el('strong', {}, outstanding(bill.left)),
    bill.extra ? el('p', {}, words('extra'), ' ', price(bill.extra)) : null,
    bill.purchases ? el('p', { class: 'money-hint' }, words('cover')) : null,
    bill.overdue ? el('p', { class: 'money-overdue' }, words('interest_note')) : null);
}

function account(card, i, today) {
  const { in_book, category, unmatched, bills } = card;
  const left = bills.reduce((s, b) => s + b.left, 0);
  return el('details', { id: 'money-account-' + i, open: bills.some(b => b.overdue) },
    el('summary', {}, el('bdi', {}, card.card), bills.length ? ' · ' + outstanding(left) : null),
    in_book == null ? null : el('p', {}, in_book ? words('yes') : words('no') + ' · ',
      in_book ? null : categoryNode('bdi', category)),
    action('money-choice-' + i, 'choice', () => open('choice', card.card)),
    ...bills.slice().reverse().map(b => billLine(b, today)),
    unmatched.length ? el('p', { class: 'money-hint' }, words('unmatched')) : null, payments(unmatched, today),
    action('money-part-' + i, 'payment', () => open('payment', card.card)));
}

export function drawMoney(data) {
  const page = byId('money');
  if (!data?.money) { found = null; page.replaceChildren(); return; }
  const keep = data.month === found?.month;
  if (keep && data.money === found.money && page.lang === document.documentElement.lang) return;
  page.lang = document.documentElement.lang;
  found = data;
  const expanded = keep ? [...page.querySelectorAll('details[open]')].map(d => d.id) : [];
  const { money, today } = data;
  page.replaceChildren(el('div', { class: 'money-income' }, ...incomePart(money, today)),
    el('div', { class: 'money-cards' }, ...cardPart(money, today)));
  for (const id of expanded) if (byId(id)) byId(id).open = true;
}

function fields(flow, card, cards) {
  // Income can be added from the sidebar before any month was opened.
  const day = found?.today ?? onDay();
  const draft = { cards: cards ?? found?.money.cards ?? [], today: day, customs: found?.money.customs };
  if (flow === 'bill') return billFields('money', draft);
  const choice = flow === 'choice';
  const answer = flow === 'income' ? null : answerFields('money', draft, card, choice);
  if (choice) return answer;
  const item = field('money-item', '', 'text', { autofocus: true });
  const kind = kinds('money-kind');
  const amount = field('money-amount', '', 'text', { inputmode: 'decimal' });
  const date = field('money-date', day, 'date', { max: day });
  const nodes = answer?.nodes ?? [label('money_name', item), label('money_kind', kind)];
  nodes.push(label('field_amount', amount), label('field_date', date));
  return { nodes, read() {
    const values = answer ? answer.read() : { item: item.value.trim(), kind: kind.value };
    if (!values) return null;
    if (!answer && !values.item) { item.focus(); return null; }
    if (!paise(amount.value)) { amount.focus(); return null; }
    return { ...values, amount: paise(amount.value), date: date.value };
  } };
}

function open(flow, card = '', given = {}) {
  const group = fields(flow, card, given.cards);
  pending = null;
  byId('money-title').textContent = words(flow === 'income' ? 'add' : flow);
  byId('money-fields').replaceChildren(...group.nodes);
  byId('money-error').textContent = '';
  byId('money-save').textContent = t('save');
  byId('money-fields').inert = false;
  read = () => {
    const values = group.read();
    return values && { ...values, flow, source: given.source, request_id: newId() };
  };
  openSheet('money-sheet');
}

/** A card bill that a message told of. The form asks what is still missing. */
export function openPayment({ card, amount, date, cards, source }) {
  open('payment', card, { cards, source });
  byId('money-amount').value = String(amount / 100);
  if (date) byId('money-date').value = date;
}

async function save(event) {
  event.preventDefault();
  if (busy) return;
  const error = byId('money-error');
  const submit = byId('money-save');
  const fields = byId('money-fields');
  const json = pending ?? read();
  if (!json) { error.textContent = t('err_invalid'); return; }
  busy = fields.inert = submit.disabled = true;
  error.textContent = '';
  try {
    const result = await send('/money', { method: 'POST', json });
    if (result.duplicates) {
      pending = { ...json, confirmed: true };
      error.textContent = words('duplicate');
      submit.textContent = t('bill_anyway');
    } else if (!result.batch_id) {
      fields.inert = false;
      error.textContent = t('statement_saved');
    } else {
      closeSheet('money-sheet');
      const answer = json.flow === 'income'
        ? [words('in'), json.item, words(json.kind), price(json.amount), dayName(json.date, onDay())].join(' · ')
        : words('saved');
      onDone({ ...result, answer });
    }
  } catch ({ code }) {
    if (['offline', 'unavailable'].includes(code)) {
      pending = json;
      error.textContent = t('bill_save_error');
      submit.textContent = t('retry');
    } else {
      pending = null;
      fields.inert = false;
      error.textContent = t(`err_${code}`);
    }
  } finally {
    busy = submit.disabled = false;
    if (error.textContent) submit.focus();
  }
}

export function connectMoney(done, today) {
  onDone = done;
  onDay = today;
  byId('open-income').addEventListener('click', () => open('income'));
  byId('money-form').addEventListener('submit', save);
}
