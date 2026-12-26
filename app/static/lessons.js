// One quiet example at a time of what can be said, until the user has done it once.
// Each is made from what is in the list, so that saying it word for word works.
import { byId } from './dom.js';
import { fill, t } from './i18n.js';
import { recall, remember } from './memory.js';
import { shownName } from './names.js';

const LESSONS = ['change', 'ask'];
const LONGEST_NAME = 20;
const learned = new Set(LESSONS.filter((name) => recall(`learned_${name}`)));
let added = []; // what is in the list for today
let all = [];

/** Also when two names only look the same on this page. */
const sameName = (one, other) => [(name) => name, shownName]
  .some((form) => form(one.item).toLowerCase() === form(other.item).toLowerCase());

/** A near amount that could have been misheard. */
function nearby(amount) {
  if (amount < 100) return amount + 10;
  return amount + (amount < 1000 ? 30 : 500);
}

/** Corrects the newest expense, if its name is easy to say and means only one entry. */
function changeExample() {
  const newest = added.reduce((best, one) => (best && best.id > one.id ? best : one), null);
  // Voice finds an entry by the words that were said, so a name shown differently would teach something that fails.
  if (!newest || shownName(newest.item) !== newest.item) return null;
  if (newest.item.length > LONGEST_NAME || !Number.isInteger(newest.amount)) return null;
  if (all.filter((one) => sameName(one, newest)).length > 1) return null;
  return fill('try_change', { item: newest.item, old: newest.amount, new: nearby(newest.amount) });
}

const EXAMPLES = { change: changeExample, ask: () => (added.length ? t('try_ask') : null) };

export function drawLesson() {
  const left = LESSONS.filter((name) => !learned.has(name));
  const example = left.map((name) => EXAMPLES[name]()).find(Boolean);
  byId('hint').textContent = example ? `${t('first_title')}: “${example}”` : '';
}

export function teachFrom(entries, today) {
  all = entries;
  added = entries.filter((one) => one.date === today);
  drawLesson();
}

/** What a spoken or typed sentence did shows what the user knows already. */
export function learnFrom({ changes, answer }) {
  const did = { change: changes.some((one) => one.before), ask: Boolean(answer) };
  for (const name of LESSONS.filter((one) => did[one] && !learned.has(one))) {
    learned.add(name);
    remember(`learned_${name}`, '1');
  }
  drawLesson();
}
