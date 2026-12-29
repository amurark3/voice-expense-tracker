// The slip above the mic: what was heard, exactly what changed, and what can be done about it.
import { button, byId, el, icon } from './dom.js';
import { dayName, rupees } from './format.js';
import { nudge } from './habit_nudge.js';
import { fill, t } from './i18n.js';
import { categoryNode, categoryPair, nameNode, namePair } from './labels.js';
import { during } from './loader.js';
import { askForNames } from './names.js';
import { soundComing } from './sound.js';

/*
 * A slip has: said, changes, text, note (all optional), loud (needs a look),
 * onEdit(entry) for the changes, and actions: [{ key, label, picture, onClick }]. Words are translation keys, except said and text.
 */
let shown = null;
let today = null;
let below = 0; // changes hidden further down the slip

export const currentSlip = () => shown;

let spent = null; // what today came to

const was = (...children) => el('del', {}, ...children);
const now = (...children) => el('ins', {}, ...children);

const words = (text, className) => el('span', { class: className }, text);

const fromTo = (before, after) => [was(before), icon('arrow'), now(after)];

function changedLines({ before, after }) {
  const lines = [];
  if (before.amount !== after.amount) {
    lines.push([nameNode('bdi', after.item), ...fromTo(words(rupees(before.amount), 'money'), words(rupees(after.amount), 'money'))]);
  }
  if (before.item !== after.item) lines.push(fromTo(...namePair(before.item, after.item)));
  if (before.category !== after.category) {
    lines.push([before.amount === after.amount ? nameNode('bdi', after.item) : null,
      ...fromTo(...categoryPair(before.category, after.category))]);
  }
  if (before.date !== after.date) {
    lines.push([before.amount === after.amount ? nameNode('bdi', after.item) : null,
      ...fromTo(words(dayName(before.date, today)), words(dayName(after.date, today)))]);
  }
  return lines;
}

function wholeLine({ before, after }) {
  const entry = after ?? before;
  const amount = el('span', { class: 'money' }, rupees(entry.amount));
  return [[nameNode('bdi', entry.item), after ? amount : was(amount)]];
}

const wordFor = ({ before, after }) => (before && after ? 'change_changed' : after ? 'change_added' : 'change_deleted');

/** The stamp says it once for all changes of a kind. A screen reader hears it with each. */
function change(one, index, all) {
  const entry = one.after ?? one.before;
  const both = one.before && one.after;
  const word = wordFor(one);
  const isTold = index > 0 && wordFor(all[index - 1]) === word;
  const when = both || entry.date === today ? null : dayName(entry.date, today);
  const head = [words(t(word), isTold ? 'unseen' : 'stamp'), both ? null : categoryNode('span', entry.category), when && words(when)];
  const parts = [
    el('span', { class: 'change-head' }, ...head),
    ...(both ? changedLines(one) : wholeLine(one)).map((line) => el('span', { class: 'change-what' }, ...line)),
  ];
  if (!one.after) return el('li', { class: 'change' }, ...parts);
  // What was saved is one tap from being put right.
  const open = el('button', { type: 'button', class: 'change', 'aria-haspopup': 'dialog' },
    el('span', {}, ...parts), icon('edit'));
  open.addEventListener('click', () => shown.onEdit(one.after));
  return el('li', {}, open);
}

/** What today comes to with this, once the list knows. */
function total() {
  if (spent === null || !shown?.changes?.some(({ after }) => after?.date === today)) return null;
  return el('p', { class: 'slip-total' }, el('span', {}, t('today')), el('span', { class: 'amount' }, rupees(spent)));
}

function drawTotal() {
  const place = byId('slip-words');
  const sum = total();
  place.querySelector('.slip-total')?.remove();
  if (sum) place.querySelector('.changes')?.after(sum);
}

function drawWords() {
  const parts = [];
  if (shown?.said) parts.push(el('p', { class: 'said' }, el('span', { class: 'unseen' }, `${t('you_said')} `), `“${shown.said}”`));
  if (shown?.changes) {
    const list = el('ul', { class: 'changes' }, ...shown.changes.map(change));
    list.addEventListener('scroll', countBelow);
    parts.push(list);
    if (total()) parts.push(total());
  }
  if (shown?.note) parts.push(el('p', { class: shown.text ? 'slip-note' : 'slip-text' }, t(shown.note)));
  if (shown?.text) parts.push(el('p', { class: 'slip-text' }, shown.text));
  const hint = nudge(shown?.nudge, 'habit-slip-mute');
  if (hint) parts.push(hint);
  byId('slip-words').replaceChildren(...parts);
}

/** Ends the list after a whole change, never through the middle of one. */
function showWhole() {
  const list = byId('slip-words').querySelector('.changes');
  if (!list) return;
  const room = list.clientHeight;
  const ends = [...list.children].map((one) => one.offsetTop + one.offsetHeight - list.offsetTop).filter((end) => end <= room + 1);
  if (ends.length && ends.length < list.children.length) list.style.maxHeight = `${ends.at(-1)}px`;
}

/** Changes that do not fit are announced as "+2", so that none goes unseen. */
function countBelow() {
  const list = byId('slip-words').querySelector('.changes');
  const end = list?.getBoundingClientRect().bottom;
  const count = [...(list?.children ?? [])].filter((one) => one.getBoundingClientRect().bottom > end + 8).length;
  if (count === below) return;
  below = count;
  drawActions();
}

function moreAction() {
  if (!below) return [];
  return [{ key: 'more', label: `+${below}`, picture: 'down', onClick: () => {
    const list = byId('slip-words').querySelector('.changes');
    const next = [...list.children].find((one) => one.getBoundingClientRect().bottom > list.getBoundingClientRect().bottom + 8);
    if (next) list.scrollTop = next.offsetTop - list.offsetTop;
  } }];
}

export function drawActions() {
  const place = byId('slip-actions');
  const focused = place.contains(document.activeElement) ? document.activeElement.dataset.key : null;
  place.replaceChildren(...[...(shown?.actions() ?? []), ...moreAction()].map((action) => button({
    ...action,
    label: t(action.label),
    onClick: ({ currentTarget }) => during(currentTarget, action.onClick()),
    className: action.key === 'close' ? 'icon-button slip-close' : 'button',
    hideLabel: action.key === 'close',
  })));
  if (soundComing()) place.append(el('p', { class: 'coming' }, icon('ring'), t(soundComing())));
  if (focused) (place.querySelector(`[data-key="${focused}"]`) ?? byId('mic')).focus();
}

export function drawSlip() {
  const slip = byId('slip');
  slip.classList.toggle('filled', Boolean(shown));
  slip.classList.toggle('loud', Boolean(shown?.loud));
  drawWords();
  showWhole();
  drawActions();
  countBelow();
  askForNames();
}

/** After names in it have changed, and with them perhaps the number of lines. */
export function refitSlip() {
  byId('slip-words').querySelector('.changes')?.style.removeProperty('max-height');
  showWhole();
  countBelow();
}

export function setSlip(slip) {
  shown = slip;
  drawSlip();
}

/** entries: the list, or nothing until it is there. */
export function setToday(day, entries = null) {
  today = day;
  spent = entries && entries.filter(({ date }) => date === day).reduce((sum, { amount }) => sum + Math.round(amount * 100), 0) / 100;
  if (entries) drawTotal();
}
