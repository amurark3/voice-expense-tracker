import { addEntry } from './api.js';
import { byId, el } from './dom.js';
import { CATEGORIES, rupees } from './format.js';
import { fill, t } from './i18n.js';
import { categoryNode } from './labels.js';
import { field, label, paise } from './money_fields.js';
import { guide } from './payguide.js';
import { dictation } from './payvoice.js';
import { closeSheet, openSheet } from './sheets.js';

const at = key => byId('pay-' + key);
const close = () => closeSheet('pay-sheet');
const button = (key, title, primary = false) => el('button', {
  id: 'pay-' + key, type: 'button', class: primary ? 'button primary' : 'button',
}, t(title));

// Keep the source stable even if the person changes the particulars before Add.
async function fingerprint(draft, fields) {
  const amount = draft.amount ?? Math.round(fields.amount * 100);
  const day = draft.date || fields.date;
  const ref = draft.reference || (draft.item || fields.item).toLowerCase();
  const bytes = new TextEncoder().encode([amount, day, ref].join('|'));
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  return 'pay:' + Array.from(hash.slice(0, 30), n => n.toString(16).padStart(2, '0')).join('');
}

function income(draft) {
  const accept = button('income', 'money_add', true);
  accept.addEventListener('click', () => {
    close();
    byId('open-income').click();
    byId('money-item').value = draft.item;
    byId('money-amount').value = draft.amount ? String(draft.amount / 100) : '';
    byId('money-date').value = draft.date;
  });
  at('title').textContent = t('pay_in');
  at('body').replaceChildren(el('p', {}, draft.item, ' ', draft.amount ? rupees(draft.amount / 100) : ''), accept);
}

function fieldsFor(draft, book) {
  const item = field('pay-item', draft.item);
  const amount = field('pay-amount', draft.amount ? String(draft.amount / 100) : '', 'text',
    { maxlength: 14, inputmode: 'decimal' });
  const date = field('pay-date', draft.date, 'date', { max: book.today });
  const category = el('select', { id: 'pay-category' }, ...[...book.customs, ...CATEGORIES].map(value =>
    categoryNode('option', value, { value })));
  category.value = 'other';
  const mic = button('mic', 'pay_say');
  const add = button('add', 'pay_add', true);
  const error = el('p', { id: 'pay-error', class: 'form-error', role: 'alert' });
  const no = button('no', draft.manual ? 'pay_no' : 'pay_not');
  no.addEventListener('click', close);
  at('body').replaceChildren(draft.sample ? el('p', { class: 'pay-example' }, t('pay_sample')) : '',
    mic, label('field_item', item), el('div', { class: 'pay-pair' },
      label('field_amount', amount), label('field_date', date)), label('field_category', category), error,
    el('div', { class: 'sheet-actions' }, no, add));
  return { item, amount, date, category, mic, add, error };
}

function read({ item, amount, date, category, error }) {
  const price = paise(amount.value);
  const wrong = !price ? amount : !item.value.trim() ? item : !date.value || date.value > date.max ? date : null;
  if (wrong) {
    error.textContent = t(wrong === item ? 'err_no_name' : 'err_invalid');
    wrong.focus();
    return null;
  }
  const result = { item: item.value.trim(), amount: price / 100, date: date.value };
  if (category.value !== 'other') result.category = category.value;
  return result;
}

function expense(draft, book, done) {
  const { amount, item } = draft;
  at('title').textContent = amount && item ? fill('pay_ask', { amount: rupees(amount / 100), name: item })
    : amount ? fill('pay_amount', { amount: rupees(amount / 100) }) : t(draft.manual ? 'pay_paid' : 'pay_check');
  const fields = fieldsFor(draft, book);
  const { mic, add, error } = fields;
  const stop = dictation(mic, fields.item, add, error);
  add.addEventListener('click', async () => {
    if (add.disabled) return;
    const values = read(fields);
    if (!values) return;
    if (draft.sample) return close();
    mic.disabled = add.disabled = true;
    error.textContent = t('mic_working');
    try {
      const result = await addEntry(values, await fingerprint(draft, values));
      if (!result.batch_id) { error.textContent = t('statement_saved'); return; }
      if (at('add') === add) close();
      done(result);
    } catch (failure) {
      error.textContent = t('err_' + (failure.code ?? 'unavailable'));
    } finally {
      mic.disabled = add.disabled = false;
    }
  });
  return stop;
}

export function connectPay(week, done) {
  let pending, stop;
  function clear() {
    stop?.();
    stop = null;
    at('body').replaceChildren();
    at('title').textContent = '';
  }
  function show(draft) {
    const book = week();
    if (!book) { pending = draft; return; }
    if (at('sheet').open) return;
    clear();
    draft.date ??= book.today;
    if (draft.flow === 'income') income(draft);
    else stop = expense(draft, book, done);
    openSheet('pay-sheet');
    at('title').focus();
  }
  const page = guide(show);
  window.payLinks(show);
  at('sheet').addEventListener('close', () => { if (!at('sheet').open) clear(); });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden && stop && at('add')?.disabled && !at('mic').disabled) close();
  });
  return { open: page.open, ready() {
    if (!byId('pay').hidden) page.draw();
    if (pending) { const next = pending; pending = null; show(next); }
  } };
}
