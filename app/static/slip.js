// The slip above the mic: what was heard, exactly what changed, and what can be done about it.
import { button, byId, el, icon } from './dom.js';
import { categoryName, dayName, rupees } from './format.js';
import { t } from './i18n.js';
import { soundComing } from './sound.js';

/*
 * A slip has: said, changes, text, note (all optional), loud (needs a look),
 * onEdit(entry) for the changes, and actions: [{ key, label, picture, onClick }]. Words are translation keys, except said and text.
 */
let shown = null;
let today = null;
let below = 0; // changes hidden further down the slip

export const currentSlip = () => shown;

const was = (...children) => el('del', {}, ...children);
const now = (...children) => el('ins', {}, ...children);

function fromTo(before, after, className) {
  return [was(el('span', { class: className }, before)), icon('arrow'), now(el('span', { class: className }, after))];
}

function changedLines({ before, after }) {
  const lines = [];
  if (before.amount !== after.amount) {
    lines.push([el('bdi', {}, after.item), ...fromTo(rupees(before.amount), rupees(after.amount), 'money')]);
  }
  if (before.item !== after.item) lines.push(fromTo(before.item, after.item));
  if (before.category !== after.category) {
    lines.push([before.amount === after.amount ? el('bdi', {}, after.item) : null,
      ...fromTo(categoryName(before.category), categoryName(after.category))]);
  }
  if (before.date !== after.date) {
    lines.push([before.amount === after.amount ? el('bdi', {}, after.item) : null,
      ...fromTo(dayName(before.date, today), dayName(after.date, today))]);
  }
  return lines;
}

function wholeLine({ before, after }) {
  const entry = after ?? before;
  const amount = el('span', { class: 'money' }, rupees(entry.amount));
  return [[el('bdi', {}, entry.item), after ? amount : was(amount)]];
}

function change(one) {
  const entry = one.after ?? one.before;
  const both = one.before && one.after;
  const word = both ? 'change_changed' : one.after ? 'change_added' : 'change_deleted';
  const when = both || entry.date === today ? null : dayName(entry.date, today);
  const head = [t(word), both ? null : categoryName(entry.category), when].filter(Boolean);
  const words = [
    el('span', { class: 'change-head' }, ...head.map((part) => el('span', {}, part))),
    ...(both ? changedLines(one) : wholeLine(one)).map((line) => el('span', { class: 'change-what' }, ...line)),
  ];
  if (!one.after) return el('li', { class: 'change' }, ...words);
  // What was saved is one tap from being put right.
  const open = el('button', { type: 'button', class: 'change', 'aria-haspopup': 'dialog' },
    el('span', {}, ...words), icon('edit'));
  open.addEventListener('click', () => shown.onEdit(one.after));
  return el('li', {}, open);
}

function drawWords() {
  const parts = [];
  if (shown?.said) parts.push(el('p', { class: 'said' }, el('span', { class: 'unseen' }, `${t('you_said')} `), `“${shown.said}”`));
  if (shown?.changes) {
    const list = el('ul', { class: 'changes' }, ...shown.changes.map(change));
    list.addEventListener('scroll', countBelow);
    parts.push(list);
  }
  if (shown?.note) parts.push(el('p', { class: shown.text ? 'slip-note' : 'slip-text' }, t(shown.note)));
  if (shown?.text) parts.push(el('p', { class: 'slip-text' }, shown.text));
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
    className: action.key === 'close' ? 'icon-button slip-close' : 'button',
    hideLabel: action.key === 'close',
  })));
  if (soundComing()) place.append(el('p', { class: 'coming' }, t(soundComing())));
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
}

export function setSlip(slip) {
  shown = slip;
  drawSlip();
}

export function setToday(day) {
  today = day;
}
