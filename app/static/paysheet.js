// The parts that every question about a payment is made of.
import { byId, el } from './dom.js';
import { rupees } from './format.js';
import { fill, t } from './i18n.js';
import { waitAt } from './loader.js';
import { closeSheet, openSheet } from './sheets.js';

export const at = key => byId('pay-' + key);
export const close = () => closeSheet('pay-sheet');
export const cash = paise => rupees(paise / 100);

export function press(key, text, job, style = 'button') {
  const node = el('button', { id: 'pay-' + key, type: 'button', class: style }, text);
  node.addEventListener('click', () => job(node));
  return node;
}

export const note = (key, words) => el('p', { class: 'pay-remark' }, words ? fill(key, words) : t(key));
export const actions = (...buttons) => el('div', { class: 'sheet-actions' }, ...buttons);
export const problem = () => el('p', { id: 'pay-error', class: 'form-error', role: 'alert' });

export function complain(text) {
  const place = at('error');
  if (place) place.textContent = text;
}

export function show(title, ...nodes) {
  at('title').textContent = title;
  at('body').replaceChildren(...nodes.filter(Boolean));
  openSheet('pay-sheet');
  at('title').focus();
}

/** One request at a time. What went wrong is said in the sheet, and the same tap tries again. */
export async function ask(button, job) {
  if (at('body').inert) return;
  const body = at('body');
  const end = waitAt(button);
  body.inert = true;
  complain('');
  try {
    await job();
  } catch (error) {
    // It may have been saved all the same. The same tap finds that out.
    complain(t(!error.code || ['offline', 'unavailable'].includes(error.code) ? 'bill_save_error' : 'err_' + error.code));
  } finally {
    end();
    body.inert = false;
  }
}
