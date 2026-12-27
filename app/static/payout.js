// "₹250 to Chaayos. Add it?" for money that went out.
import { addEntry } from './api.js';
import { newId } from './dom.js';
import { fill, t } from './i18n.js';
import { freeMark, guess, mark, moved, standing } from './paybook.js';
import { payFields } from './payfields.js';
import { learn, refuse } from './paymemory.js';
import { actions, ask, at, cash, close, complain, note, press, problem, show } from './paysheet.js';
import { dictation } from './payvoice.js';
import { muteQuestion } from './paymute.js';

const REMARKS = { saved: 'pay_there', gone: 'pay_gone', near: 'money_duplicate' };

export const remark = (state, draft, book) => state ? note(REMARKS[state]) : moved(draft, book) ? note('pay_swap') : null;

function titleOf({ item, amount }, { manual, flow }) {
  if (item && amount) return fill('pay_ask', { amount: cash(amount), name: item });
  if (amount) return fill(flow === 'cash' ? 'pay_cash' : 'pay_amount', { amount: cash(amount) });
  return t(manual ? 'pay_paid' : 'pay_check');
}

/** The mark is made of what the bank wrote. Only what it left out comes from the form. */
export const markOf = (draft, values, state, book) => {
  const whole = { flow: draft.flow, amount: draft.amount || values.amount, date: draft.date || values.date,
    item: draft.payee || values.item, reference: draft.reference };
  return state === 'saved' || state === 'gone' ? freeMark(whole, book) : mark(whole);
};

function saver(draft, fields, { book, state, done }) {
  let id = null;
  return button => {
    const values = fields.read();
    if (!values) return;
    if (draft.sample) return close();
    const { choice, ...entry } = values;
    // A category that is only the app's guess stays a guess, which later choices may replace.
    if (fields.isPicked() || draft.known) entry.category = choice;
    ask(button, async () => {
      id ??= draft.manual ? newId() : await markOf(draft, values, state, book);
      const result = await addEntry({ ...entry, amount: entry.amount / 100 }, id).catch(error => {
        if (error.code !== 'not_found') throw error;
      });
      if (!result?.batch_id) return complain(t(result ? 'pay_there' : 'pay_gone'));
      if (draft.payee) await learn(draft.payee, { item: entry.item, category: choice });
      close();
      done(result);
    });
  };
}

export async function askExpense(draft, tools) {
  const { book, today, customs } = tools;
  const state = draft.manual || draft.sample || !draft.amount ? null : await standing({ ...draft, item: draft.payee ?? '', named: draft.item }, book);
  const onName = name => (name.trim() ? guess(name, book) : 'other');
  const fields = payFields(draft, { today, customs, onName, onInput: values => { at('title').textContent = titleOf(values, draft); } });
  const save = saver(draft, fields, { ...tools, state });
  // The same message with the bank's own number cannot be a second payment.
  const over = state === 'saved' && draft.reference;
  const add = press('add', t(state ? 'bill_anyway' : 'pay_add'), save, 'button primary');
  const taken = draft.flow === 'cash';
  const no = press('no', t(over ? 'close' : draft.manual ? 'pay_no' : taken ? 'buy_later' : 'pay_not'), async () => {
    if (!over && !draft.manual && !draft.sample && !taken && await refuse(draft.payee)) return muteQuestion(draft);
    close();
  }, over ? 'button primary' : 'button');
  const mic = press('mic', '', () => {});
  const error = problem();
  show(titleOf(draft, draft), draft.sample ? note('pay_sample') : remark(state, draft, book), taken && !over ? note('pay_cash_note') : null,
    over ? null : fields.line, actions(no, over ? null : add), error, over || draft.usual ? null : mic, over ? null : fields.more);
  if (over) return null;
  return dictation(mic, fields.item, add, error, fields.named);
}

