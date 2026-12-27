import { readBill, saveBill } from './bill_api.js';
import { review, values, warning } from './bill_review.js';
import { byId, newId } from './dom.js';
import { t } from './i18n.js';
import { during } from './loader.js';
import { closeSheet, openSheet } from './sheets.js';

const at = name => byId('bill-' + name);
const close = () => closeSheet('bill-sheet');

function problem(code) {
  if (['no_visitor', 'limit', 'invalid'].includes(code)) return 'err_' + code;
  if (['too_large', 'bill_format'].includes(code)) return 'bill_format';
  return 'bill_failed';
}

function complain(wrong) {
  const message = { shop: 'err_no_name', people: 'bill_people', share: 'bill_share_error', date: 'bill_date' };
  at('error').textContent = t(message[wrong] ?? 'err_invalid');
  at(wrong).setAttribute('aria-invalid', 'true');
  at(wrong).focus();
}

async function record(form, state, fields, onDone) {
  state.busy = true;
  form.inert = true;
  try {
    const result = await saveBill({ ...fields, request_id: state.id, confirmed: state.confirmed });
    if (result.changes) {
      if (at('form') === form) close();
      onDone(result);
    } else if (at('form') === form) {
      warning(result.duplicate, result.mismatch, true);
      state.confirmed = true;
      at('save').textContent = t('bill_anyway');
      form.inert = false;
      at('warning').focus();
    }
  } catch (error) {
    if (at('form') === form) {
      at('error').textContent = t(['limit', 'invalid', 'no_visitor'].includes(error.code) ? problem(error.code) : 'bill_save_error');
      form.inert = false;
      at('save').focus();
    }
  } finally {
    form.inert = false;
    state.busy = false;
  }
}

function showReview(draft, onDone) {
  const form = review(draft);
  const state = { id: newId(), busy: false, confirmed: false };
  at('status').textContent = '';
  at('title').textContent = t('bill_review');
  at('title').focus();
  values(draft);
  form.addEventListener('input', event => {
    if (state.busy) return;
    event.target.removeAttribute('aria-invalid');
    at('error').textContent = '';
    state.confirmed = false;
    values(draft);
  });
  form.addEventListener('keydown', event => {
    if (event.key === 'Enter' && event.target.tagName === 'INPUT') event.preventDefault();
  });
  form.addEventListener('submit', event => {
    event.preventDefault();
    if (state.busy) return;
    const { wrong, fields } = values(draft);
    if (wrong) return complain(wrong);
    at('error').textContent = '';
    during(at('save'), record(form, state, fields, onDone));
  });
}

async function scan(file, controller, onDone) {
  at('manual').hidden = true;
  at('ring').hidden = false;
  at('title').textContent = t('bill_open');
  at('status').textContent = t('bill_wait');
  openSheet('bill-sheet');
  const still = setTimeout(() => {
    if (!controller.signal.aborted && at('sheet').open) at('status').textContent = t('bill_still');
  }, 15000);
  const result = await readBill(file, controller).catch(error => ({ reason: problem(error.code) }));
  clearTimeout(still);
  if (!at('sheet').open || controller.signal.reason === 'closed') return;
  at('ring').hidden = true;
  if (result.reason) {
    at('status').textContent = t(result.reason);
    at('manual').hidden = ['bill_pending', 'bill_declined', 'bill_unpaid'].includes(result.reason);
  } else showReview(result, onDone);
}

export function connectBills({ openAdd, onDone }) {
  let controller;
  const file = at('file');
  function read(photo) {
    controller = new AbortController();
    scan(photo, controller, onDone);
  }
  byId('open-bill').addEventListener('click', () => file.click());
  file.addEventListener('change', () => {
    const [photo] = file.files;
    file.value = '';
    if (photo) read(photo);
  });
  at('sheet').addEventListener('close', () => {
    controller?.abort('closed');
    at('review').replaceChildren();
  });
  at('cancel').addEventListener('click', close);
  at('manual').addEventListener('click', () => { close(); openAdd(); });
  return { read };
}
