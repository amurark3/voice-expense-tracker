// Money that came in. A salary is asked about once more: some of it can go towards a goal right away.
import { send } from './api.js';
import { el, newId } from './dom.js';
import { dayName } from './format.js';
import { fill, t } from './i18n.js';
import { standing } from './paybook.js';
import { payFields } from './payfields.js';
import { learn, refuse } from './paymemory.js';
import { muteQuestion } from './paymute.js';
import { markOf, remark } from './payout.js';
import { askRefund } from './payback.js';
import { actions, ask, cash, close, complain, note, press, problem, show } from './paysheet.js';

const titleOf = ({ item, amount }) => (item ? fill('pay_in', { amount: cash(amount), name: item }) : fill('pay_in_plain', { amount: cash(amount) }));

/** What to put aside: the goal's plan for a month, but no more than is missing or came in. */
function share(goal, came) {
  const month = goal.monthly ?? (goal.rate_day ? goal.rate_day * 30 : goal.needs_month);
  const round = month < 1000 ? Math.ceil(month) : Math.ceil(month / 50) * 50;
  return Math.min(round, goal.left, Math.floor(came / 100));
}

/** One tap or "Not now". Nothing is moved by itself. */
function putAside(came, { week, done, choose }) {
  const { goals, habits } = week();
  const later = press('later', t('buy_later'), close);
  const goal = goals?.goals.find(one => one.id === goals.first);
  if (goal) {
    const amount = share(goal, came);
    if (!(amount > 0)) return;
    const id = newId();
    const put = press('aside', fill('pay_aside_put', { amount: cash(amount * 100) }), button => ask(button, async () => {
      const result = await send('/goals/' + encodeURIComponent(goal.id) + '/moves',
        { method: 'POST', json: { amount, kind: 'put', request_id: id } });
      close();
      done({ changes: [], ...result, answer: fill('pay_aside_goal', { amount: cash(amount * 100), name: goal.name }) });
    }), 'button primary');
    return show(t('pay_aside'), el('p', { class: 'pay-remark' }, fill('pay_aside_goal', { amount: cash(amount * 100), name: goal.name })),
      actions(later, put), problem());
  }
  const keep = goals && habits?.ready ? habits.findings.find(one => one.saves > 0)?.saves : null;
  if (!keep) return;
  const pick = press('pick', t('pay_aside_pick'), () => { close(); choose(Math.round(keep)); }, 'button primary');
  show(t('pay_aside'), note('pay_aside_habit', { amount: cash(Math.round(keep) * 100) }), actions(later, pick));
}

export async function askIncome(draft, tools) {
  const { book, today, done } = tools;
  const state = draft.amount ? await standing({ ...draft, item: draft.payee }, book) : null;
  const over = state === 'saved';
  const fields = payFields(draft, { today, customs: [], onInput: null });
  let id = null;
  let again = false;
  const add = press('add', t(state ? 'bill_anyway' : 'pay_add'), button => {
    const values = fields.read();
    if (!values) return;
    ask(button, async () => {
      id ??= newId();
      const source = await markOf(draft, values, state, book);
      const { choice: kind, ...entry } = values;
      const result = await send('/money', { method: 'POST',
        json: { flow: 'income', ...entry, kind, source, request_id: id, confirmed: again || Boolean(state) } });
      if (result.duplicates) {
        again = true;
        id = null;
        button.textContent = t('bill_anyway');
        return complain(t('money_duplicate'));
      }
      if (!result.batch_id) return complain(t('pay_there'));
      if (draft.payee) await learn(draft.payee, { item: entry.item, kind });
      close();
      done({ ...result, answer: [t('money_in'), entry.item, t(`money_${kind}`), cash(entry.amount), dayName(entry.date, today)].join(' · ') });
      if (kind === 'salary') putAside(entry.amount, tools);
    });
  }, 'button primary');
  const no = press('no', t(over ? 'close' : 'pay_not'), async () => {
    if (!over && await refuse(draft.payee)) return muteQuestion(draft);
    close();
  }, over ? 'button primary' : 'button');
  show(draft.amount ? titleOf(draft) : t('pay_in_check'), remark(state, draft, book), over ? null : fields.line,
    actions(no, over ? null : add), problem(), over ? null : fields.more);
}

/** "From Ramesh, ₹500": only the person knows whether it is income. */
export function askPerson(draft, tools) {
  show(fill('pay_person', { amount: cash(draft.amount), name: draft.item }), actions(
    press('back', t('pay_back'), () => askRefund({ ...draft, flow: 'refund', paidBack: true }, tools)),
    press('income', t('pay_income'), () => askIncome(draft, tools))),
  press('no', t('pay_not'), async () => (await refuse(draft.payee) ? muteQuestion(draft) : close()), 'pot-link'));
}
