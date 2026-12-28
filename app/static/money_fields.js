// The same card nickname and answer are used for a typed payment and a bank row.
import { el } from './dom.js';
import { CATEGORIES, grouped, readAmount } from './format.js';
import { t } from './i18n.js';
import { categoryNode } from './labels.js';

export function paise(value) {
  const text = value.trim().replace(/^₹\s*/, '');
  if (!/^(?:\p{Nd}+|\p{Nd}{1,2}(?:,\p{Nd}{2})*,\p{Nd}{3}|\p{Nd}{1,3}(?:,\p{Nd}{3})+)(?:\.\p{Nd}{1,2})?$/u.test(text)) return null;
  const amount = readAmount(text);
  return amount && Math.round(amount * 100);
}

export const label = (key, field) => el('label', {}, t(key), field.tagName === 'SELECT'
  ? el('div', { class: 'select' }, field) : field);

export function field(id, value = '', type = 'text', more = {}) {
  const node = el('input', { type, id, required: true, autocomplete: 'off', maxlength: 60, ...more });
  node.value = value ?? '';
  return node;
}

const option = value => el('option', { value }, value ? t(`money_${value}`) : '—');

export function kinds(id, kind = 'other') {
  const select = el('select', { id }, ...['salary', 'business', 'interest', 'gift', 'other'].map(option));
  select.value = kind;
  return select;
}

function nickname(id, cards, initial) {
  const input = field(id + '-card', initial, 'text', { list: id + '-names' });
  const list = el('datalist', { id: id + '-names' }, ...cards.map(c => el('option', { value: c.card })));
  return { input, nodes: [label('money_card', input), list] };
}

export function answerFields(id, draft, initial = '', change = false) {
  const { input, nodes } = nickname(id, draft.cards, initial);
  const radio = value => el('input', { type: 'radio', id: id + '-' + value, name: id + '-answer', value, required: true });
  const yes = radio('yes'), no = radio('no');
  const ask = el('fieldset', { id: id + '-answer', class: 'money-answer' },
    el('legend', {}, t('money_ask')), el('label', {}, yes, t('money_yes')), el('label', {}, no, t('money_no')));
  const choices = [...new Set([...(draft.customs || []), ...CATEGORIES])];
  const category = el('select', { id: id + '-category' }, option(''),
    ...choices.map(value => categoryNode('option', value, { value })));
  const group = label('field_category', category);
  const note = el('p', { class: 'money-hint' });
  const update = () => { group.hidden = !no.checked; };
  function load() {
    const card = draft.cards.find(c => c.card.toLowerCase() === input.value.trim().toLowerCase());
    const known = card?.in_book != null;
    yes.checked = card?.in_book === true;
    no.checked = card?.in_book === false;
    category.value = card?.category ?? '';
    ask.hidden = known && !change;
    note.textContent = ask.hidden ? t(yes.checked ? 'money_yes' : 'money_no') : '';
    ask.disabled = category.disabled = ask.hidden;
    update();
  }
  input.readOnly = change;
  input.addEventListener('input', load);
  yes.addEventListener('change', update);
  no.addEventListener('change', update);
  load();
  function read() {
    const bad = !input.value.trim() ? input : !yes.checked && !no.checked ? yes : no.checked && !category.value ? category : null;
    if (bad) { bad.focus(); return null; }
    return { card: input.value.trim(), in_book: yes.checked, category: no.checked ? category.value : null };
  }
  return { nodes: [...nodes, ask, group, note], read };
}

export function billFields(id, draft) {
  const bill = draft.bill ?? {};
  const { input, nodes } = nickname(id, draft.cards, bill.card);
  const amount = field(id + '-amount', bill.amount ? grouped(bill.amount / 100) : '', 'text', { inputmode: 'decimal' });
  const date = field(id + '-date', bill.date, 'date', { max: draft.today });
  const due = field(id + '-due', bill.due, 'date', { required: false });
  nodes.push(label('money_total', amount), label('money_issue', date), label('money_due', due));
  function read() {
    const bad = !input.value.trim() ? input : !paise(amount.value) ? amount :
      !date.value || date.value > draft.today ? date : due.value && due.value < date.value ? due : null;
    if (bad) { bad.focus(); return null; }
    return { card: input.value.trim(), amount: paise(amount.value), date: date.value, due: due.value || null };
  }
  return { nodes, read };
}
