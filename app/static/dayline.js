// The navy line below a calendar: the chosen day, what was bought on it and what it came to.
import { el } from './dom.js';
import { rupees } from './format.js';
import { nameNode } from './labels.js';

/** Names stay nodes, so that they change in place once they are known in the language of the page. */
const items = (top) => top.flatMap(({ item, amount }, index) =>
  [index ? ', ' : null, nameNode('bdi', item), ` ${rupees(amount)}`].filter(Boolean));

export function dayLine() {
  const title = el('strong', {});
  const about = el('small', {});
  const sum = el('span', { class: 'amount' });
  const node = el('div', { class: 'day-line-card', role: 'status' }, el('span', {}, title, about), sum);
  return { node, say({ title: name, top = [], note = '', amount }) {
    title.replaceChildren(name);
    about.replaceChildren(...(top?.length ? items(top) : [note]));
    sum.replaceChildren(amount);
  } };
}

/** The dearest entries of a day, under one name each. */
export function dearest(entries, most = 3) {
  const sums = new Map();
  for (const { item, amount } of entries) sums.set(item, (sums.get(item) ?? 0) + Math.round(amount * 100));
  const total = [...sums.values()].reduce((all, one) => all + one, 0);
  const top = [...sums].sort((a, b) => b[1] - a[1]).slice(0, most).map(([item, paise]) => ({ item, amount: paise / 100 }));
  return { total: total / 100, top };
}
