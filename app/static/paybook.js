// Compares a payment with the book, on the phone. No name or amount is sent anywhere to be looked up.
import { send } from './api.js';
import { CATEGORIES } from './format.js';

const PATIENCE = 4000;
const EMPTY = { entries: [], income: [], saved: [], gone: [], refunds: [], back: [], cards: [], learned: {}, shops: {} };
const STEADY = 500000; // From here on, the same payer and amount every month is a salary. In paise.
const FIRM = /\b(?:ltd|limited|pvt|private|llp|inc|corp|company|technologies|solutions|services|industries|enterprises|bank)\b/i;

/** Without the book there is still a prompt. The server checks again before it saves. */
export async function readBook() {
  let timer;
  const late = new Promise(resolve => { timer = setTimeout(resolve, PATIENCE); });
  const book = await Promise.race([send('/pay/book').catch(() => null), late]);
  clearTimeout(timer);
  return { ...EMPTY, ...(book ?? { missing: true }) };
}

export const plain = name => (name ?? '').toLowerCase().replace(/[^\p{L}\p{M}\p{N}]/gu, '');

export function alike(one, other) {
  const [a, b] = [plain(one), plain(other)];
  return Boolean(a && b) && (a === b || (Math.min(a.length, b.length) >= 4 && (a.includes(b) || b.includes(a))));
}

const apart = (a, b) => Math.abs(Date.parse(a) - Date.parse(b)) / 86400000;

export async function digest(text) {
  const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return Array.from(new Uint8Array(hash), n => n.toString(16).padStart(2, '0')).join('');
}

/** The same message gives the same mark, whatever the person changes before Add. The server marks bank statements alike. */
export async function mark(draft, copy = 0) {
  const parts = [draft.amount, draft.date, draft.reference || (draft.item ?? '').toLowerCase()];
  if (draft.flow && draft.flow !== 'expense') parts.push(draft.flow); // Both ends of one transfer carry the same number.
  return 'pay:' + (await digest([...parts, ...(copy ? [copy] : [])].join('|'))).slice(0, 60);
}

const inBook = (source, book) => book.saved.includes(source) || book.refunds.includes(source) ||
  book.income.some(one => one.source === source);

/** Whether it is there already: 'saved', 'gone' (taken out again), 'near' (looks the same) or null. */
export async function standing(draft, book) {
  const source = await mark(draft);
  if (inBook(source, book)) return 'saved';
  if (book.gone.includes(source)) return 'gone';
  const same = (row, days) => row.amount === draft.amount && apart(row.date, draft.date) <= days;
  if (draft.flow === 'income') return book.income.some(row => same(row, 1) && alike(row.item, draft.item)) ? 'near' : null;
  return [...book.entries, ...book.back].some(row => same(row, 1) && (alike(row.item, draft.item) || alike(row.item, draft.named) ||
    (same(row, 0) && (!draft.item || (row.source && !draft.reference))))) ? 'near' : null;
}

/** A mark that is still free, for a second payment that looks the same. Only after a tap that says so. */
export async function freeMark(draft, book) {
  for (let copy = 0; ; copy += 1) {
    const source = await mark(draft, copy);
    if (!inBook(source, book) && !book.gone.includes(source)) return source;
  }
}

export function guess(item, book) {
  const name = item.trim().toLowerCase();
  const shop = Object.entries(book.shops).find(([, words]) => new RegExp('\\b(?:' + words + ')\\b').test(name))?.[0];
  const found = Object.hasOwn(book.learned, name) ? book.learned[name] : shop;
  return found ?? 'other';
}

export const isOwn = category => !CATEGORIES.includes(category);

/** What kind of income it is. sure: no need to ask whether a friend only paid them back. */
export function kindOf(draft, book) {
  if (draft.kind) return { kind: draft.kind, sure: true };
  const before = book.income.filter(row => alike(row.item, draft.item));
  const known = before.find(row => row.kind !== 'other');
  if (known) return { kind: known.kind, sure: true };
  const steady = before.some(row => row.date.slice(0, 7) < draft.date.slice(0, 7) && draft.amount >= STEADY &&
    Math.abs(row.amount - draft.amount) <= draft.amount * 0.15);
  return { kind: steady ? 'salary' : 'other', sure: steady || before.length > 0 || FIRM.test(draft.item) };
}

/** Expenses that a refund can come off: the same shop first, then the exact amount, then the latest. */
export function refundable(draft, book) {
  const fits = row => alike(row.item, draft.item) || alike(row.item, draft.named);
  const rows = book.entries.filter(row => row.amount >= draft.amount && row.date <= draft.date);
  const best = [...rows].sort((a, b) => fits(b) - fits(a) || (b.amount === draft.amount) - (a.amount === draft.amount) ||
    b.date.localeCompare(a.date));
  return { fit: best.find(fits) ?? null, others: best.slice(0, 5) };
}

/** Pairs of the same amount out and in within a day: money that only moved. Returns their places in the list. */
export function swaps(drafts) {
  const found = new Set();
  drafts.forEach((out, i) => {
    if (out.flow !== 'expense' || !out.amount) return;
    const j = drafts.findIndex((one, k) => one.flow === 'income' && !found.has(k) && one.amount === out.amount &&
      apart(one.date, out.date) <= 1);
    if (j >= 0) found.add(i).add(j);
  });
  return found;
}

/** The other half of such a pair, when it is in the book already. */
export const moved = (draft, book) => (draft.flow === 'income' ? book.entries : book.income)
  .some(row => row.amount === draft.amount && apart(row.date, draft.date) <= 1);
