// Several payments in one link: one list with ticks, one tap, one Undo.
import { send } from './api.js';
import { el, newId } from './dom.js';
import { dayName } from './format.js';
import { fill, t } from './i18n.js';
import { categoryNode } from './labels.js';
import { freeMark, mark, standing, swaps } from './paybook.js';
import { actions, ask, cash, close, complain, note, press, problem, show } from './paysheet.js';

const WHY = { saved: 'pay_there', gone: 'pay_gone', near: 'money_duplicate' };
const nameOf = ({ item, flow, kind }) => item || t(flow === 'income' ? 'money_' + (kind ?? 'other') : 'cat_other');

function rowOf(draft, today, repaint) {
  const tick = el('input', { type: 'checkbox' });
  tick.checked = draft.ticked;
  tick.addEventListener('change', repaint);
  const why = el('small', { class: 'pay-why' }, draft.state ? t(WHY[draft.state]) : '');
  const income = draft.flow === 'income';
  const node = el('label', { class: 'pay-row' }, tick, el('span', {}, el('bdi', {}, nameOf(draft)),
    el('small', {}, income ? t('money_in') + ' · ' + t(`money_${draft.kind ?? 'other'}`) : categoryNode('span', draft.category),
      ' · ', dayName(draft.date, today)), why), el('strong', {}, (income ? '+ ' : '') + cash(draft.amount)));
  return { draft, tick, why, node };
}

const pack = ({ draft, tick }) => ({
  flow: draft.flow, item: nameOf(draft).slice(0, 60), amount: draft.amount, date: draft.date, source: draft.source,
  confirmed: Boolean(tick.sure || draft.state), ...(draft.flow === 'income' ? { kind: draft.kind ?? 'other' }
    : draft.known ? { category: draft.category, chosen: true } : {}) });

/** Marks what is there already and what only moved. A message that came twice counts once. */
async function sorted(drafts, book) {
  const seen = [];
  const swapped = swaps(drafts);
  const found = [];
  for (const [i, draft] of drafts.entries()) {
    const whole = { ...draft, item: draft.payee };
    const own = await mark(whole);
    const twice = seen.includes(own);
    if (twice && draft.reference) continue;
    const state = twice ? 'near' : await standing(whole, book);
    const source = await freeMark(whole, { ...book, saved: [...book.saved, ...seen] });
    seen.push(source);
    found.push({ ...draft, state, source, moved: swapped.has(i), ticked: !state && !swapped.has(i) });
  }
  return found;
}

export async function askMany(drafts, { book, today, done, left }) {
  const add = press('add', '', button => save(button), 'button primary');
  const ticked = () => rows.filter(({ tick }) => tick.checked);
  const count = () => {
    add.textContent = fill('pay_add_many', { count: ticked().length });
    add.disabled = !ticked().length;
  };
  const list = await sorted(drafts, book);
  const rows = list.map(draft => rowOf(draft, today, count));
  let id = newId();
  async function save(button) {
    const picked = ticked();
    await ask(button, async () => {
      const result = await send('/pay/several', { method: 'POST',
        json: { request_id: id, rows: picked.map(pack) } });
      if (result.duplicates) {
        for (const place of result.duplicates) {
          const { tick, why } = picked[place];
          tick.checked = false;
          tick.sure = true;
          why.textContent = t('money_duplicate');
        }
        id = newId();
        return complain(t('money_duplicate'));
      }
      if (!result.batch_id) return complain(t('pay_there'));
      close();
      done({ ...result, answer: result.changes.length ? null : t('money_saved') });
    });
    count();
  }
  count();
  show(fill('pay_many', { count: rows.length }), list.some(draft => draft.moved) ? note('pay_swap') : null, left ? note('pay_left', { count: left }) : null,
    el('div', { class: 'pay-list' }, ...rows.map(({ node }) => node)), actions(press('no', t('buy_later'), close), add), problem());
}
