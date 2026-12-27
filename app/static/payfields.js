// What can be changed about a payment before it is added. Folded away while nothing is missing.
import { el } from './dom.js';
import { CATEGORIES, dayName } from './format.js';
import { t } from './i18n.js';
import { categoryNode } from './labels.js';
import { field, kinds, label, paise } from './money_fields.js';
import { at } from './paysheet.js';

function categories(chosen, customs) {
  const select = el('select', { id: 'pay-category' }, ...[...new Set([...customs, ...CATEGORIES])].map(value =>
    categoryNode('option', value, { value })));
  select.value = chosen;
  return select;
}

/** onName(name): the category to show for a name that was typed or said, until the person picks one. */
export function payFields(draft, { today, customs, onName, onInput }) {
  const income = draft.flow === 'income';
  const item = field('pay-item', draft.item);
  const amount = field('pay-amount', draft.amount ? String(draft.amount / 100) : '', 'text', { maxlength: 14, inputmode: 'decimal' });
  const date = field('pay-date', draft.date, 'date', { max: today });
  const choice = income ? kinds('pay-kind', draft.kind) : categories(draft.category, customs);
  let picked = false;
  const line = el('p', { id: 'pay-line' });
  const nameOf = () => (income ? el('span', {}, t(`money_${choice.value}`)) : categoryNode('span', choice.value));
  function paint() {
    line.replaceChildren(nameOf(), ' · ', date.value ? dayName(date.value, today) : '—');
    onInput?.({ item: item.value.trim(), amount: paise(amount.value) });
  }
  function named() {
    if (!picked && !income) choice.value = onName(item.value);
    paint();
  }
  item.addEventListener('input', named);
  amount.addEventListener('input', paint);
  date.addEventListener('input', paint);
  choice.addEventListener('change', () => { picked = true; paint(); });
  const missing = !draft.item || !draft.amount || !draft.date;
  const more = el('details', { id: 'pay-more', open: missing }, el('summary', {}, t('savings_change')),
    label(income ? 'money_name' : 'field_item', item),
    el('div', { class: 'pay-pair' }, label('field_amount', amount), label('field_date', date)),
    label(income ? 'money_kind' : 'field_category', choice));
  paint();
  return { line, more, item, named, isPicked: () => picked, choice, read: () => read({ item, amount, date, choice, more }) };
}

function read({ item, amount, date, choice, more }) {
  const price = paise(amount.value);
  const wrong = !price ? amount : !item.value.trim() ? item : !date.value || date.value > date.max ? date : null;
  if (!wrong) return { item: item.value.trim(), amount: price, date: date.value, choice: choice.value };
  more.open = true;
  at('error').textContent = t(wrong === item ? 'err_no_name' : 'err_invalid');
  wrong.focus();
  return null;
}
