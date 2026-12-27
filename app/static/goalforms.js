// Each sheet owns its inputs and retry id. An old response cannot close a newer sheet.
import { byId, el, newId } from './dom.js';
import { dateName, readAmount, rupees } from './format.js';
import { action, days, line, pot, progress, target } from './goalpage.js';
import { fill, t } from './i18n.js';
import { waitAt } from './loader.js';

const field = key => byId('named-' + key);
const value = key => field(key).value;
function money(key) {
  const raw = value(key).trim().replace(/^₹\s*/, '');
  // readAmount also accepts separators. Require one unambiguous Indian or western grouping first.
  const groups = /^(?:\p{Nd}+|\p{Nd}{1,2}(?:,\p{Nd}{2})*,\p{Nd}{3}|\p{Nd}{1,3}(?:,\p{Nd}{3})+)(?:\.\p{Nd}{1,2})?$/u;
  return groups.test(raw) ? readAmount(raw) : null;
}
const path = goal => '/goals/' + encodeURIComponent(goal.id);

function input(key, title, initial = '', options = { inputmode: 'decimal' }) {
  const box = el('input', { id: 'named-' + key, autocomplete: 'off', 'aria-describedby': 'named-error', ...options });
  box.value = String(initial ?? '');
  return el('label', {}, t(title), box);
}

function incorrect(key) {
  field('error').textContent = t(key === 'name' ? 'goals_question' : 'err_invalid');
  field(key).setAttribute('aria-invalid', 'true');
  field(key).focus();
}

function form(label, submit, ...items) {
  const save = el('button', { type: 'submit', class: 'button primary wide', id: 'named-save' }, t(label));
  const node = el('form', { id: 'named-form', novalidate: true }, ...items, save);
  node.addEventListener('submit', event => { event.preventDefault(); submit(save); });
  return node;
}

function show(title, ...items) {
  field('title').textContent = title;
  field('content').replaceChildren(...items);
  field('error').textContent = '';
  if (!field('sheet').open) field('sheet').showModal();
  field('sheet').scrollTop = 0;
  field('title').focus({ preventScroll: true });
}

function amounts(left, count) {
  const paise = Math.round(left * 100);
  const portion = n => rupees(Math.ceil(paise * n / count) / 100);
  return fill('goals_pace', { month: portion(Math.min(30, count)), day: portion(1) });
}

function firstDeposit({ deposit, target, name, icon }, save) {
  const submit = button => {
    if (!value('name').trim()) return incorrect('name');
    if (!money('target')) return incorrect('target');
    save(button, deposit.url, 'POST', {
      name: value('name').trim(), icon, target: money('target'), expected_saved: deposit.amount,
    });
  };
  const node = form('save', submit, input('name', 'goals_question', name, { type: 'text' }),
    input('target', 'goals_target', target),
    target ? el('p', { class: 'pot-note' }, t('habits_suggest')) : null,
    el('p', { class: 'pot-tip' }, fill('habits_open_pot', { amount: rupees(deposit.amount) })));
  show(t('goals_new'), node);
  field(name ? 'target' : 'name').focus();
}

function fields(goal, today, save, remove) {
  if (goal.deposit) return firstDeposit(goal, save);
  const editing = goal.id != null;
  const saved = () => money('saved') ?? 0;
  const preview = el('p', { class: 'goal-preview', role: 'status' });
  const change = button => {
    if (!value('name').trim()) return incorrect('name');
    if (!money('target')) return incorrect('target');
    if (field('by').validity?.badInput || (value('by') && value('by') !== goal.by && value('by') < today)) return incorrect('by');
    if (value('saved').trim() && !saved() && !/^0+(\.00?)?$/.test(value('saved').trim())) return incorrect('saved');
    const body = { name: value('name'), target: money('target') };
    if (goal.habit) {
      body.icon = goal.icon;
      if (value('monthly').trim() && !money('monthly')) return incorrect('monthly');
      if (money('monthly')) body.monthly = money('monthly');
    }
    if (editing || value('by')) body.by = value('by') || null;
    if (editing || saved()) body.saved = saved();
    if (editing) {
      for (const key of Object.keys(body)) if (body[key] === goal[key]) delete body[key];
      if (!Object.keys(body).length) return field('sheet').close();
    }
    save(button, editing ? path(goal) : '/goals', editing ? 'PATCH' : 'POST', body);
  };
  const node = form('save', change, input('name', 'goals_question', goal.name, { type: 'text' }),
    input('target', 'goals_target', goal.target),
    goal.habit && goal.target ? el('p', { class: 'pot-note' }, t('habits_suggest')) : null,
    goal.habit ? input('monthly', 'habits_month_plan', goal.monthly) : null,
    input('by', 'goals_when', goal.by, { type: 'date' }),
    input('saved', editing ? 'goals_in_it' : 'goals_already', editing ? goal.saved : ''), preview);
  // Below Save and apart from it, and it asks once more.
  if (editing) node.append(action('named-delete', 'button wide goal-delete', () => remove(goal), t('goals_delete')));
  function update(event) {
    event?.target.removeAttribute('aria-invalid');
    field('error').textContent = '';
    const count = days(today, value('by'));
    const left = (Math.round(money('target') * 100) - Math.round(saved() * 100)) / 100;
    preview.textContent = count >= 0 && left > 0 ? amounts(left, Math.max(1, count)) : '';
  }
  show(t(editing ? 'goals_edit' : 'goals_new'), node);
  if (goal.habit) field(goal.name ? 'target' : 'name').focus();
  node.addEventListener('input', update);
  update();
}

function movement(goal, kind, save) {
  const putting = kind === 'put';
  const label = putting ? 'goals_put' : 'goals_take';
  const quick = [100, 500, 1000].filter(n => putting || n <= goal.saved).map(n =>
    action('quick-' + n, 'button', () => {
      field('amount').value = String(n);
      field('amount').removeAttribute('aria-invalid');
      field('error').textContent = '';
      field('amount').focus();
    }, rupees(n)));
  const send = button => {
    const amount = money('amount');
    if (!amount) return incorrect('amount');
    if (!putting && amount > goal.saved) {
      incorrect('amount');
      field('error').textContent = fill('goals_max_take', { amount: rupees(goal.saved) });
      return;
    }
    save(button, path(goal) + '/moves', 'POST', { amount, kind }, goal);
  };
  show(goal.name, line('pot-pair mini-pot', pot(goal), line('', rupees(goal.saved), ' ', targetOf(goal))),
    form(label, send, line('pot-actions', ...quick), input('amount', 'field_amount')),
    el('p', { class: 'pot-note' }, t('goals_note')));
}

const targetOf = goal => fill('goals_of', { amount: rupees(goal.target) });

function receipt(goal, before, today, edit) {
  const sooner = before.ready_on && goal.ready_on && days(goal.ready_on, before.ready_on);
  const reached = goal.state === 'reached';
  const dates = goal.moves.map(m => m.day).sort();
  const count = dates.length && days(dates[0], dates.at(-1)) + 1;
  let text = goal.ready_on ? fill('goals_ready', { date: dateName(goal.ready_on) }) : goal.text;
  if (sooner > 0) text = fill(sooner === 1 ? 'goals_one_sooner' : 'goals_sooner', { count: sooner });
  if (reached && count) text = fill(count === 1 ? 'goals_one_done' : 'goals_done', { count, amount: rupees(goal.saved) });
  show(goal.name, progress(goal, today, before.saved), text ? line('pot-tip reward', text) : null,
    reached ? action('named-next', 'button primary wide', () => edit({}), t('goals_new')) :
      action('named-done', 'button primary wide', () => field('sheet').close(), t('mic_done')));
}

export function goalForms({ write, today, read, report, showPicker }) {
  let last, busy = false;
  const sheet = field('sheet');
  const edit = goal => fields(goal, today(), save, remove);
  const move = (goal, kind) => movement(goal, kind, save);
  async function save(button, url, method, body, before) {
    if (busy) return;
    const signature = JSON.stringify([url, method, body]);
    if (last?.signature !== signature) last = { signature, id: newId() };
    busy = true;
    const end = waitAt(button);
    const current = () => sheet.open && field('content').contains(button);
    try {
      const filled = await write(url, method, body, last.id, before);
      last = null;
      if (!current()) return;
      const previous = before ?? filled;
      if (!previous) return sheet.close();
      // A successful move must never look retryable if the following read fails.
      let goal;
      try { goal = await read(previous); } catch { if (current()) sheet.close(); return report('err_start'); }
      if (current()) receipt(goal, previous, today(), edit);
    } catch (error) {
      if (error.code === 'no_visitor') return showPicker();
      const key = error.code === 'offline' ? 'err_offline' : 'savings_failed';
      if (current()) field('error').textContent = t(key);
      else report(key);
    } finally { busy = false; end(); }
  }
  function remove(goal) {
    show(t('goals_delete') + ': ' + goal.name, goal.saved ? line('pot-tip', fill('goals_warning', { amount: rupees(goal.saved) })) : null,
      line('pot-actions', action('named-cancel', 'button', () => sheet.close(), t('cancel')),
        action('named-confirm', 'button primary', b => save(b, path(goal), 'DELETE', {}), t('goals_delete'))));
  }
  function welcome(goal, words) {
    const count = goal.by && days(today(), goal.by);
    const pace = count > 0 ? amounts(goal.left, count) : goal.rate_day > 0
      ? amounts(goal.rate_day * 30, 30) : goal.text;
    show(words || t('goals_title'), line('pot-pair mini-pot', pot(goal), line('', line('pot-name', goal.name), target(goal))),
      el('p', { class: 'pot-answer' }, el('strong', {}, fill('goals_opened', { name: goal.name })), ' ', pace, ' ', t('goals_ask')),
      line('pot-actions', action('named-edit', 'button', () => edit(goal), t('goals_edit')),
        action('named-put', 'button primary', () => move(goal, 'put'), t('goals_put'))));
  }
  return { edit, move, remove, welcome, receipt: (goal, before) => receipt(goal, before, today(), edit) };
}
