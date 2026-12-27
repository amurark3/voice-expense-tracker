import { el, icon } from './dom.js';
import { CATEGORIES, dayName, readAmount, rupees } from './format.js';
import { fill, t } from './i18n.js';
import { categoryNode } from './labels.js';

function control(row, key, type = 'text') {
  const options = { id: 'statement-' + key + '-' + row.index, type, autocomplete: 'off' };
  if (key === 'amount') Object.assign(options, { inputmode: 'decimal', maxlength: 14 });
  if (key === 'item') options.maxlength = 60;
  if (key === 'date') options.max = row.today;
  const input = el('input', options);
  input.value = key === 'amount' ? (row.amount ? String(row.amount / 100) : '') : row[key];
  row.fields[key] = input;
  return el('label', {}, t(`field_${key}`), input);
}

function editedPaise(value) {
  // A decimal comma or a mistyped separator must never turn a small expense into a large one.
  const normalized = value.trim().replace(/^₹\s*/, '');
  if (!/^(?:\p{Nd}+|\p{Nd}{1,2}(?:,\p{Nd}{2})*,\p{Nd}{3}|\p{Nd}{1,3}(?:,\p{Nd}{3})+)(?:\.\p{Nd}{1,2})?$/u.test(normalized)) return null;
  const amount = readAmount(normalized);
  return amount && Math.round(amount * 100);
}

function editor(row, customs, update) {
  const choices = new Set([...customs, ...CATEGORIES, row.category]);
  const select = el('select', { id: 'statement-category-' + row.index },
    ...Array.from(choices, value => categoryNode('option', value, { value })));
  select.value = row.category;
  row.fields = { category: select };
  const box = el('div', { class: 'statement-fields' }, control(row, 'item'),
    el('div', { class: 'pair' }, control(row, 'date', 'date'), control(row, 'amount')),
    el('label', {}, t('field_category'), el('div', { class: 'select' }, select)));
  for (const field of Object.values(row.fields)) field.addEventListener('input', () => {
    field.removeAttribute('aria-invalid');
    const { item, date, amount, category } = row.fields;
    row.item = item.value.trim();
    row.date = date.value;
    row.amount = editedPaise(amount.value);
    row.category = category.value;
    row.confirmed = false;
    paint(row);
    update();
  });
  return box;
}

function paint(row) {
  row.name.textContent = row.item || t('bill_shop');
  row.price.textContent = row.amount ? rupees(row.amount / 100) : '—';
  // The day stands above the row, unless it was corrected since.
  const details = [row.date !== row.under && row.date && dayName(row.date, row.today),
    row.reason && t(`statement_${row.reason}`), row.check && t('statement_check')].filter(Boolean).join(' · ');
  row.info.replaceChildren(categoryNode('span', row.category), details ? ' · ' + details : '');
  row.edit.setAttribute('aria-label', t('edit_title') + ' · ' + row.name.textContent);
}

function line(row, customs, update) {
  row.pick = el('input', { id: 'statement-pick-' + row.index, type: 'checkbox' });
  row.pick.checked = row.selected;
  row.pick.disabled = row.reason === 'saved';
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
  function update() {
    const checked = picked();
    const amount = checked.reduce((sum, r) => sum + (r.amount || 0), 0);
    save.disabled = !checked.length;
    save.textContent = fill(checked.length === 1 ? 'statement_one' : 'statement_save',
      { count: checked.length, amount: rupees(amount / 100) });
    error.textContent = '';
  }
  const list = el('div', { class: 'statement-list' });
  for (const selected of [true, false]) {
    const section = rows.filter(r => r.selected === selected);
    if (section.length) list.append(el('h3', {}, t(selected ? 'statement_out' : 'statement_apart')),
      ...groups(section, draft, update));
  }
  update();
  return { picked, update, save, error, list, footer: el('div', { class: 'statement-foot' }, error, save) };
}

export function selection(view) {
  const rows = view.picked();
  for (const row of rows) {
    const wrong = !row.item ? 'item' : !row.amount ? 'amount' : !row.date || row.date > row.today ? 'date' : null;
    if (wrong) {
      if (!row.box || row.box.hidden) row.edit.click();
      view.error.textContent = t(wrong === 'item' ? 'err_no_name' : 'err_invalid');
      row.fields[wrong].setAttribute('aria-invalid', 'true');
      row.fields[wrong].focus();
      return null;
    }
  }
  return rows.map(({ item, amount, date, category, original, source, confirmed }) =>
    ({ item, amount, date, category, source, confirmed: !!confirmed, chosen: category !== original }));
}

export function recheck(view, indices) {
  const picked = view.picked();
  for (const i of indices) {
    picked[i].reason = 'duplicate';
    picked[i].pick.checked = false;
    paint(picked[i]);
  }
  view.update();
  view.error.textContent = t('statement_duplicate');
  picked[indices[0]].pick.focus();
}
