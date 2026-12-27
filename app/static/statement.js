import { readDocument, saveDocument } from './bill_api.js';
import { byId, el, newId } from './dom.js';
import { rupees } from './format.js';
import { fill, t } from './i18n.js';
import { during } from './loader.js';
import { closeSheet, openSheet } from './sheets.js';
import { leftOut, recheck, review, selection } from './statement_review.js';

const base = '/api/statements';
const at = name => byId('statement-' + name);

const fileWords = key => fill(key, { pdf: 'PDF', csv: 'CSV', excel: 'Excel', reader: 'Sarvam', size: '4 MB', word: 'Statement' });

function problem(code) {
  if (['limit', 'invalid', 'no_visitor', 'undo_conflict'].includes(code)) return 'err_' + code;
  if (['statement_locked', 'statement_limit', 'statement_format'].includes(code)) return code;
  return code === 'too_large' ? 'statement_limit' : 'statement_error';
}

// What to do next. The password itself is never asked for.
const HELP = {
  open: ['statement_where'], statement_format: ['statement_where'],
  statement_locked: ['statement_unlock_print', 'statement_unlock_bank'], statement_limit: ['statement_shorter'],
};

function help(key) {
  const steps = HELP[key] ?? [];
  at('help').hidden = !steps.length;
  at('help').replaceChildren(...steps.map(step => el('li', {}, fileWords(step))));
}

async function record(view, fields, onDone) {
  view.busy = true;
  view.list.inert = true;
  view.error.textContent = '';
  try {
    const result = await saveDocument(base, fields);
    view.retry = null;
    if (result.duplicates) {
      view.list.inert = false;
      recheck(view, result.duplicates);
    } else if (!result.batch_id) {
      view.list.inert = false;
      for (const row of view.picked()) {
        row.pick.checked = false;
        row.pick.disabled = true;
      }
      view.update();
      view.error.textContent = t('statement_saved');
    } else {
      if (at('save') === view.save) closeSheet('statement-sheet');
      if (!result.tip || fields.bill || fields.rows.some(r => r.flow && r.flow !== 'expense')) {
        result.answer = t('money_saved');
        onDone(result);
        return;
      }
      const { item, count, amount } = result.tip;
      const key = result.tip.plan ? 'statement_plan' : count > 1 ? 'statement_tip' : 'statement_single';
      result.answer = fill(key, { item, count, amount: rupees(amount / 100) });
      onDone(result);
    }
  } catch (error) {
    // If the reply was lost, retry exactly the same selection and id.
    if (['invalid', 'limit', 'no_visitor', 'undo_conflict'].includes(error.code)) {
      view.list.inert = false;
      view.error.textContent = t(problem(error.code));
    } else {
      view.retry = fields;
      view.error.textContent = t('bill_save_error');
    }
    view.save.focus();
  } finally {
    view.busy = false;
  }
}

function show(draft, onDone) {
  at('title').textContent = t('money_review');
  at('status').textContent = [draft.warning && t('statement_warning'), leftOut(draft.rows)].filter(Boolean).join(' ');
  at('privacy').hidden = true;
  const view = review(draft);
  at('review').replaceChildren(view.list, view.footer);
  at('title').focus();
  view.save.addEventListener('click', () => {
    if (view.busy || view.save.disabled) return;
    const rows = selection(view);
    if (!rows) return;
    const bill = view.bill?.read();
    if (view.bill && !bill) { view.error.textContent = t('err_invalid'); return; }
    if (rows.length || bill) during(view.save, record(view, view.retry ?? { rows, bill, request_id: newId() }, onDone));
  });
}

async function read(file, controller, onDone) {
  at('type').hidden = at('choose').hidden = true;
  help();
  at('status').textContent = t('statement_wait');
  try {
    if (file.size > 4 * 1024 * 1024) throw { code: 'too_large' };
    const draft = await readDocument(base, file, controller, false, at('card').checked);
    if (!controller.signal.aborted && at('sheet').open) show(draft, onDone);
  } catch (error) {
    if (controller.signal.reason === 'closed' || !at('sheet').open) return;
    at('type').hidden = at('choose').hidden = false;
    const key = problem(error.code);
    at('status').textContent = fileWords(key);
    help(key);
    at('choose').focus();
  }
}

export function connectStatements(onDone) {
  let controller;
  const file = at('file');
  byId('open-statement').addEventListener('click', () => {
    at('title').textContent = t('money_open');
    at('card').checked = at('type').hidden = at('privacy').hidden = at('choose').hidden = false;
    for (const part of ['privacy', 'choose', 'limit']) {
      at(part === 'limit' ? 'status' : part).textContent = fileWords(part === 'privacy' ? 'money_privacy' : 'statement_' + part);
    }
    help('open');
    openSheet('statement-sheet');
  });
  at('choose').addEventListener('click', () => file.click());
  file.addEventListener('change', () => {
    const [statement] = file.files;
    file.value = '';
    if (!statement) return;
    controller = new AbortController();
    read(statement, controller, onDone);
  });
  at('sheet').addEventListener('close', () => {
    controller?.abort('closed');
    at('review').replaceChildren();
  });
}
