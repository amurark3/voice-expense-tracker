// Money that came back: a refund, or a friend's share. It makes one expense smaller and is never income.
import { send } from './api.js';
import { el, newId } from './dom.js';
import { dayName } from './format.js';
import { fill, t } from './i18n.js';
import { nameNode } from './labels.js';
import { mark, refundable, standing } from './paybook.js';
import { actions, ask, cash, close, complain, note, press, problem, show } from './paysheet.js';

function choices(rows, today, chosen) {
  return el('fieldset', { class: 'pay-choices' }, el('legend', {}, t('pay_off_which')), ...rows.map(row => {
    const pick = el('input', { type: 'radio', name: 'pay-entry', value: row.id });
    pick.checked = row === chosen;
    const name = nameNode('span', row.item);
    return el('label', {}, pick, name, el('small', {}, dayName(row.date, today)), el('strong', {}, cash(row.amount)));
  }));
}

export async function askRefund(draft, { book, today, done }) {
  const whole = { ...draft, item: draft.payee };
  const title = draft.item ? fill('pay_refund', { amount: cash(draft.amount), name: draft.item })
    : fill('pay_refund_plain', { amount: cash(draft.amount) });
  const leave = text => press('no', t(text), close, text === 'close' ? 'button primary' : 'button');
  if (book.missing) return show(title, note('err_start'), actions(leave('close')));
  if (await standing(whole, book) === 'saved') return show(title, note('pay_there'), actions(leave('close')));
  const { fit, others } = refundable(draft, book);
  if (!others.length) return show(title, note('pay_off_nothing'), actions(leave('close')));
  // One that fits is offered by itself. Otherwise the person says which.
  const rows = fit && !draft.paidBack ? [fit] : others;
  const list = choices(rows, today, fit && !draft.paidBack ? fit : null);
  const id = newId();
  const off = press('off', t('pay_off'), button => {
    const entry = Number(list.querySelector('input:checked')?.value);
    if (!entry) return complain(t('pay_off_which'));
    ask(button, async () => {
      const result = await send('/pay/refund', { method: 'POST',
        json: { entry, amount: draft.amount, source: await mark(whole), request_id: id } });
      if (!result.batch_id) return complain(t('pay_there'));
      close();
      done(result);
    });
  }, 'button primary');
  show(title, list, actions(leave('pay_none'), off), problem());
}
