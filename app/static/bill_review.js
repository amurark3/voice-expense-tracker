import { byId, el } from './dom.js';
import { CATEGORIES, grouped, readAmount, rupees } from './format.js';
import { fill, t } from './i18n.js';
import { categoryNode } from './labels.js';
import { askForNames } from './names.js';

const at = name => byId('bill-' + name);
const money = amount => amount ? grouped(amount / 100) : '';
const paise = name => Math.round(readAmount(at(name).value) * 100) || null;

function field(name, label, value, check, attributes = {}) {
  const input = el('input', {
    id: 'bill-' + name, type: 'text', autocomplete: 'off', maxlength: 60,
    'aria-describedby': check && 'bill-check', ...attributes,
  });
  input.value = value;
  return el('label', { class: check && 'bill-uncertain' }, label, input);
}

const price = (name, label, amount, check) =>
  field(name, label, money(amount), check, { inputmode: 'decimal', maxlength: 14 });

function sharing() {
  const select = el('select', { id: 'bill-mode' },
    ...['all', 'equal', 'mine'].map(mode => el('option', { value: mode }, t(`bill_${mode}`))));
  select.value = 'all';
  return el('div', { class: 'bill-share' },
    el('label', {}, t('bill_yours'), el('div', { class: 'select' }, select)),
    el('div', { id: 'bill-count', hidden: true },
      field('people', t('bill_people'), '2', false, { inputmode: 'numeric', maxlength: 3 })),
    el('div', { id: 'bill-part', hidden: true }, price('share', t('bill_mine'), null, false)));
}

function category(draft, check) {
  const options = new Set([...(draft.customs ?? []), ...CATEGORIES, draft.category]);
  const select = el('select', { id: 'bill-category', 'aria-describedby': check && 'bill-check' },
    ...Array.from(options, value => categoryNode('option', value, { value })));
  select.value = draft.category;
  return el('label', { class: check && 'bill-uncertain' }, t('field_category'), el('div', { class: 'select' }, select));
}

function differs(draft, rows, total) {
  if (!total || draft.incomplete || !rows.length || rows.includes(null)) return false;
  const difference = total - rows.reduce((a, b) => a + b, 0);
  return Math.abs(difference) > 100 && Math.abs(difference - (draft.extras ?? 0)) > 100;
}

function items(draft) {
  const count = draft.items.length;
  if (!count) return null;
  const details = el('details', { id: 'bill-details', class: 'bill-items' },
    el('summary', {}, fill(count === 1 ? 'bill_item' : 'bill_items', { count })),
    el('div', { class: 'pair' },
      el('span', { id: 'bill-name-heading' }, t('field_item')),
      el('span', { id: 'bill-amount-heading' }, t('field_amount'))),
    ...draft.items.map((item, i) => el('div', { class: 'pair' },
      field('name-' + i, null, item.name, item.check,
        { 'aria-labelledby': 'bill-name-heading', 'aria-describedby': null }),
      field('amount-' + i, null, money(item.amount), item.check, { inputmode: 'decimal', maxlength: 14,
        'aria-labelledby': 'bill-amount-heading bill-name-' + i, 'aria-describedby': null }))));
  details.open = differs(draft, draft.items.map(item => item.amount), draft.total);
  return details;
}

export function review(draft) {
  const uncertain = name => draft.check.includes(name);
  const check = draft.check.length;
  const form = el('form', { id: 'bill-form', novalidate: true },
    check ? el('p', { id: 'bill-check', class: 'bill-note' }, t('bill_check')) : null,
    field('shop', t('bill_shop'), draft.shop, uncertain('shop')),
    el('div', { class: 'pair' },
      field('date', t('field_date'), draft.date, uncertain('date'), { type: 'date', max: draft.today }),
      price('total', t('bill_total'), draft.total, uncertain('total'))),
    draft.has_extras ? el('p', { class: 'bill-extras' }, fill('bill_extras', { amount: rupees(draft.extras / 100) })) : null,
    category(draft, uncertain('category')), sharing(),
    el('p', { id: 'bill-warning', role: 'status', class: 'bill-note', tabindex: -1 }),
    el('p', { id: 'bill-error', role: 'alert', class: 'form-error' }),
    el('button', { id: 'bill-save', class: 'button primary wide', type: 'submit' }),
    items(draft));
  at('review').replaceChildren(form);
  if (draft.customs?.length) askForNames();
  return form;
}

function portion(total, mode) {
  if (mode === 'all') return total;
  if (mode === 'mine') return paise('share') <= total ? paise('share') : null;
  const people = readAmount(at('people').value);
  return Number.isInteger(people) && people >= 2 && people <= total && people <= 999
    ? Math.floor((total + Math.floor(people / 2)) / people) : null;
}

export function warning(duplicate, mismatch, tapped = false) {
  at('warning').textContent = [duplicate && t('bill_duplicate'), mismatch && t('bill_mismatch'),
    tapped && mismatch && t('bill_confirm')].filter(Boolean).join(' ');
}

export function values(draft) {
  const shop = at('shop').value.trim();
  const date = at('date').value;
  const mode = at('mode').value;
  const total = paise('total');
  const share = portion(total, mode);
  const rows = draft.items.map((_, index) => paise('amount-' + index));
  const mismatch = differs(draft, rows, total);
  at('count').hidden = mode !== 'equal';
  at('part').hidden = mode !== 'mine';
  at('save').textContent = share ? fill('bill_save', { amount: rupees(share / 100) }) : t('save');
  warning(false, mismatch);
  const wrong = !shop ? 'shop' : !date || date > draft.today ? 'date' : !total ? 'total'
    : !share ? (mode === 'mine' ? 'share' : 'people') : null;
  return { wrong, fields: {
    shop, date, total, mode, items: rows, extras: draft.extras, incomplete: draft.incomplete,
    suggested: draft.suggested,
    category: at('category').value === draft.category ? undefined : at('category').value,
    people: mode === 'equal' ? readAmount(at('people').value) : null,
    share: mode === 'mine' ? share : null,
  } };
}
