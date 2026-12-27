// What a payment link opens. A link can only ask: nothing is saved without a tap in the sheet.
import { fill, t } from './i18n.js';
import { openPayment } from './money.js';
import { guess, kindOf, mark, readBook } from './paybook.js';
import { askRefund } from './payback.js';
import { guide } from './payguide.js';
import { askIncome, askPerson } from './payin.js';
import { askMany } from './paymany.js';
import { lookUp } from './paymemory.js';
import { askExpense } from './payout.js';
import { actions, at, cash, close, press, show } from './paysheet.js';

/** Adds what the book and this phone know. payee is the name in the message, item the one to save. */
async function complete(draft, book, today) {
  const { item, category, kind, usual, out } = await lookUp(draft.item);
  const date = draft.date == null ? today : draft.date > today ? '' : draft.date;
  const whole = { ...draft, payee: draft.item, date, item: item ?? draft.item, usual, out };
  if (draft.flow === 'income') {
    const found = kind ? { kind, sure: true } : kindOf(whole, book);
    return { ...whole, kind: found.kind, sure: found.sure || !whole.item || !whole.amount,
      item: whole.item || (found.kind === 'other' ? '' : t(`money_${found.kind}`)) };
  }
  return { ...whole, known: Boolean(category), category: category ?? (whole.item ? guess(whole.item, book) : 'other') };
}

async function toCard(draft, name, { cards }) {
  const known = cards.filter(({ card }) => name && card.toUpperCase().includes(name));
  const source = await mark({ ...draft, flow: 'card' });
  close();
  openPayment({ ...draft, card: known.length === 1 ? known[0].card : name, cards, source });
}

/** Sent to CRED or to a card: a bill is no spending, and a purchase is. */
function askDoubt(draft, { book, again }) {
  show(fill('pay_doubt', { amount: cash(draft.amount), name: draft.item || draft.card || '…' }), actions(
    press('purchase', t('pay_purchase'), () => again({ ...draft, flow: 'expense' })),
    press('card', t('statement_card'), () => toCard(draft, draft.card, book))),
  press('no', t('pay_not'), close, 'pot-link'));
}

function askCard(draft, { book }) {
  show(fill('pay_card', { amount: cash(draft.amount) }), actions(press('no', t('pay_not'), close),
    press('card', t('pay_card_open'), () => toCard(draft, draft.item, book), 'button primary')));
}

const FLOWS = { expense: askExpense, cash: askExpense, doubt: askDoubt, income: (draft, tools) => (draft.sure ? askIncome : askPerson)(draft, tools),
  refund: askRefund, card: askCard,
  self: draft => show(fill('pay_self', { amount: cash(draft.amount) }), actions(press('no', t('close'), close, 'button primary'))) };

const SAMPLE = { flow: 'expense', item: 'Chaayos', payee: '', amount: 25000, category: 'chai_snacks', sample: true };
const MANUAL = { flow: 'expense', item: '', payee: '', category: 'other', manual: true };
const canList = ({ flow, amount, date }) => amount && date && ['expense', 'income'].includes(flow);

export function connectPay({ week, done, photo, choose }) {
  const queue = [];
  let stop, busy = false;

  /** Returns what ends the microphone of the sheet, if it has one. */
  async function ask({ drafts, left, single, sample, manual }) {
    const { today, customs } = week();
    const tools = { book: await readBook(), today, customs, week, done, choose, left,
      again: draft => { queue.unshift({ single: draft }); close(); } };
    if (sample || manual) return askExpense({ ...(sample ? SAMPLE : MANUAL), date: today }, tools);
    if (single) return FLOWS[single.flow](single, tools);
    const all = await Promise.all(drafts.map(draft => complete(draft, tools.book, today)));
    const known = all.filter(draft => !draft.out);
    const list = known.filter(canList);
    const singles = list.length > 1 ? known.filter(draft => !canList(draft) && draft.flow !== 'self') : known;
    queue.push(...singles.map(draft => ({ single: draft })));
    return list.length > 1 ? askMany(list, tools) : null;
  }

  async function next() {
    if (busy || !week() || at('sheet').open || !queue.length) return;
    busy = true;
    const found = queue.shift();
    try {
      if (found.photo) photo(found.photo);
      else if (found.guide) page.open();
      else stop = await ask(found);
    } finally {
      busy = false;
    }
    next();
  }

  const receive = found => { queue.push(found); next(); };
  const page = guide(() => receive({ sample: true }));
  window.payLinks(receive);
  at('sheet').addEventListener('close', () => {
    if (at('sheet').open) return;
    stop?.();
    stop = null;
    at('body').replaceChildren();
    at('title').textContent = '';
    next();
  });
  at('body').addEventListener('keydown', event => {
    if (event.key === 'Enter' && event.target.id?.startsWith('pay-') && event.target.tagName === 'INPUT') at('add')?.click();
  });
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop?.(true); });
  return { open: page.open, ready() { page.draw(); next(); } };
}
