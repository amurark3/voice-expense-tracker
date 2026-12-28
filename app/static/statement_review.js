import { el, icon } from './dom.js';
import { CATEGORIES, dayName, grouped, rupees } from './format.js';
import { fill, t } from './i18n.js';
import { answerFields, billFields, kinds, label, paise } from './money_fields.js';
import { categoryNode } from './labels.js';

function control(row, key, type = 'text') {
  const options = { id: 'statement-' + key + '-' + row.index, type, autocomplete: 'off' };
  if (key === 'amount') Object.assign(options, { inputmode: 'decimal', maxlength: 14 });
  if (key === 'item') options.maxlength = 60;
  if (key === 'date') options.max = row.today;
  const input = el('input', options);
  input.value = key === 'amount' ? (row.amount ? grouped(row.amount / 100) : '') : row[key];
  row.fields[key] = input;
  return el('label', {}, t(`field_${key}`), input);
}

function editor(row, customs, update) {
  const choices = new Set([...customs, ...CATEGORIES, row.category].filter(Boolean));
  const select = el('select', { id: 'statement-category-' + row.index },
    ...Array.from(choices, value => categoryNode('option', value, { value })));
  select.value = row.category;
  const income = row.flow === 'income';
  row.fields = income ? { kind: kinds('statement-kind-' + row.index, row.kind) } :
    row.flow === 'payment' ? {} : { category: select };
  const box = el('div', { class: 'statement-fields' }, control(row, 'item'),
    el('div', { class: 'pair' }, control(row, 'date', 'date'), control(row, 'amount')),
    income ? label('money_kind', row.fields.kind) : row.fields.category && label('field_category', select));
  for (const field of Object.values(row.fields)) field.addEventListener('input', () => {
    field.removeAttribute('aria-invalid');
    const { item, date, amount, category } = row.fields;
    row.item = item.value.trim();
    row.date = date.value;
    row.amount = paise(amount.value);
    if (category) row.category = category.value;
    if (income) row.kind = row.fields.kind.value;
    row.confirmed = false;
    paint(row);
    update();
  });
  return box;
}

const why = reason => t((['loan', 'received', 'duplicate'].includes(reason) ? 'money_' : 'statement_') + reason);

/** One line that says how many are not ticked, and why. */
export function leftOut(rows) {
  const left = rows.filter(row => !row.selected);
  if (!left.length) return '';
  const counts = new Map();
  for (const row of left) {
    const reason = why(row.reason || 'check');
    counts.set(reason, (counts.get(reason) ?? 0) + 1);
  }
  const list = [...counts].sort(([, a], [, b]) => b - a).map(([reason, count]) => `${reason} (${count})`).join(', ');
  return fill('statement_left', { count: left.length, total: rows.length, list });
}

function paint(row) {
  row.name.textContent = row.item || t('bill_shop');
  row.price.textContent = row.amount ? rupees(row.amount / 100) : '—';
  // The day stands above the row, unless it was corrected since.
  const details = [row.date !== row.under && row.date && dayName(row.date, row.today),
    row.reason && why(row.reason), row.check && t('statement_check')].filter(Boolean).join(' · ');
  const tag = row.kind ? t(`money_${row.kind}`) : row.flow === 'payment' || row.flow === 'skip'
    ? null : categoryNode('span', row.category);
  row.info.replaceChildren(...[tag, tag && details ? ' · ' : '', details].filter(Boolean));
  row.edit.setAttribute('aria-label', t('edit_title') + ' · ' + row.name.textContent);
}

function line(row, customs, update) {
  row.pick = el('input', { id: 'statement-pick-' + row.index, type: 'checkbox' });
  row.pick.checked = row.selected;
  row.pick.disabled = row.reason === 'saved' || row.flow === 'skip';
  row.pick.addEventListener('change', () => {
    row.confirmed = row.pick.checked && row.reason === 'duplicate';
    update();
  });
  row.edit = el('button', { type: 'button', class: 'icon-button', id: 'statement-edit-' + row.index,
    'aria-expanded': 'false' }, icon('edit'));
  row.name = el('bdi');
  row.price = el('strong');
  row.info = el('small');
  const label = el('label', {}, row.pick, el('span', {}, row.name, row.price, row.info));
  const section = el('li', { class: row.check ? 'statement-unclear' : '' }, label);
  if (!row.pick.disabled) section.append(row.edit);
  row.edit.addEventListener('click', () => {
    if (!row.box) {
      row.box = editor(row, customs, update);
      section.append(row.box);
    } else row.box.hidden = !row.box.hidden;
    row.edit.setAttribute('aria-expanded', String(!row.box.hidden));
    if (!row.box.hidden) row.fields.item.focus();
  });
  paint(row);
  if (row.ask) section.append(el('div', { class: 'statement-fields' }, ...row.ask.nodes));
  return section;
}

function groups(rows, draft, update) {
  const days = new Map();
  for (const row of rows) {
    if (!days.has(row.date)) days.set(row.date, el('ul'));
    days.get(row.date).append(line(row, draft.customs, update));
  }
  return [...days.keys()].sort().reverse().flatMap(date => [
    el('h4', {}, date ? dayName(date, draft.today) : t('bill_date')), days.get(date),
  ]);
}

export function review(draft) {
  const rows = draft.rows.map((r, index) => ({ ...r, index, under: r.date, today: draft.today, original: r.category }));
  const error = el('p', { class: 'form-error', role: 'alert' });
  const save = el('button', { id: 'statement-save', type: 'button', class: 'button primary wide', 'aria-live': 'polite' });
  const picked = () => rows.filter(r => r.pick.checked && !r.pick.disabled);
  const bill = draft.bill && billFields('statement-bill', draft);
  function update() {
    const checked = picked();
    const sum = group => rupees(group.reduce((total, r) => total + (r.amount || 0), 0) / 100);
    save.disabled = !bill && !checked.length;
    const totals = ['income', 'payment', 'expense'].flatMap(flow => {
      const group = checked.filter(r => (r.flow === 'purchase' ? 'expense' : r.flow) === flow);
      const key = { income: 'money_in', payment: 'money_card_payments', expense: 'money_out' }[flow];
      return group.length ? [t(key) + ' ' + sum(group)] : [];
    });
    save.textContent = draft.cards ? [t('save'), ...totals].join(' · ') :
      fill(checked.length === 1 ? 'statement_one' : 'statement_save', { count: checked.length, amount: sum(checked) });
    error.textContent = '';
  }
  const list = el('div', { class: 'statement-list' });
  if (bill) list.append(el('h3', {}, t('statement_card')), ...bill.nodes, el('p', { class: 'money-hint' }, t('money_cover')));
  sections(list, rows, draft, update);
  update();
  return { picked, update, bill, save, error, list, footer: el('div', { class: 'statement-foot' }, error, save) };
}

function sections(list, rows, draft, update) {
  const groupsByCard = new Map();
  for (const row of rows) {
    if (row.flow !== 'payment' || row.reason === 'saved') continue;
    const key = row.card || row.index;
    if (!groupsByCard.has(key)) {
      row.ask = answerFields('money-pay-' + row.index, draft, row.card);
      groupsByCard.set(key, row.ask);
    }
    row.choice = groupsByCard.get(key);
  }
  const heading = r => r.flow === 'payment' && r.reason !== 'saved' ? 'money_card_payments' :
    !r.selected ? 'statement_apart' : r.flow === 'income' ? 'money_in' : 'statement_out';
  for (const key of ['money_card_payments', 'money_in', 'statement_out', 'statement_apart']) {
    const section = rows.filter(r => heading(r) === key);
    if (section.length) list.append(el('h3', {}, t(key)), ...groups(section, draft, update));
  }
}

export function selection(view) {
  const rows = view.picked();
  for (const row of rows) {
    if (row.choice && !(row.details = row.choice.read())) {
      view.error.textContent = t('money_ask');
      return null;
    }
    const wrong = !row.item ? 'item' : !row.amount ? 'amount' : !row.date || row.date > row.today ? 'date' : null;
    if (wrong) {
      if (!row.box || row.box.hidden) row.edit.click();
      view.error.textContent = t(wrong === 'item' ? 'err_no_name' : 'err_invalid');
      row.fields[wrong].setAttribute('aria-invalid', 'true');
      row.fields[wrong].focus();
      return null;
    }
  }
  return rows.map(({ item, amount, date, category, original, source, confirmed, flow, kind, details }) =>
    ({ item, amount, date, category, source, flow, kind, ...details, confirmed: !!confirmed, chosen: category !== original }));
}

export function recheck(view, indices) {
  const picked = view.picked();
  for (const i of indices) {
    picked[i].reason = 'duplicate';
    picked[i].pick.checked = false;
    paint(picked[i]);
  }
  view.update();
  view.error.textContent = t('money_duplicate');
  picked[indices[0]].pick.focus();
}
