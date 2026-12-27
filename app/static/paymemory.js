// What was chosen for a payer or shop, on this phone only. The name in the message is kept as a mark, not as text.
import { recall, remember } from './memory.js';
import { digest, plain } from './paybook.js';

const PLACE = 'payments';
const MOST = 200;
const OFTEN = 3;

function read() {
  try {
    const known = JSON.parse(recall(PLACE));
    return known && typeof known === 'object' && !Array.isArray(known) ? known : {};
  } catch {
    return {};
  }
}

const keyOf = async name => (await digest(plain(name))).slice(0, 16);

async function change(name, next) {
  if (!plain(name)) return null;
  const key = await keyOf(name);
  const { [key]: before = {}, ...rest } = read();
  const after = next(before);
  remember(PLACE, JSON.stringify(Object.fromEntries([...Object.entries(rest).slice(1 - MOST), [key, after]])));
  return after;
}

/** { item, category, kind } of the last time, usual: three times the same way, out: not to be asked about. */
export async function lookUp(name) {
  if (!plain(name)) return {};
  const { times = 0, ...known } = read()[await keyOf(name)] ?? {};
  return { ...known, usual: times >= OFTEN };
}

export const learn = (name, chosen) => change(name, ({ item, category, kind, times = 0 }) => ({
  ...chosen,
  times: item === chosen.item && category === chosen.category && kind === chosen.kind ? times + 1 : 1,
}));

/** Returns whether it is time to ask if messages about this name should be left out. */
export async function refuse(name) {
  const after = await change(name, before => ({ ...before, no: (before.no ?? 0) + 1 }));
  return Boolean(after && after.no % OFTEN === 0);
}

export const leaveOut = name => change(name, before => ({ ...before, out: true }));

export const leftOut = () => Object.values(read()).filter(one => one.out).length;

export function askAgain() {
  const known = Object.entries(read()).map(([key, { out, no, ...rest }]) => [key, rest]);
  remember(PLACE, JSON.stringify(Object.fromEntries(known)));
}
