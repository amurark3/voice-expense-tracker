// "Change a habit, see the saving": tap what they could change, and see what it adds up to.
import { button, el } from './dom.js';
import { box, rupees, words } from './habit_charts.js';

const KINDS = ['often', 'small', 'day', 'same'];
const MOST = 5;

/** Until the server has written its own, the habits themselves are the choices. */
export const swapsFrom = data => data.findings.filter(f => f.saves > 0 && KINDS.includes(f.kind)).slice(0, MOST)
  .map(({ id, name, saves }) => ({ id, label: name, saves, named: true }));

const sum = (swaps, picked) => swaps.reduce((all, one) => all + (picked.has(one.id) ? one.saves : 0), 0);

/** Which ones are chosen. The first one is, until they tap something themselves. */
export function createPicks() {
  let picked = new Set();
  let touched = false;
  let isOwn = false; // whether the server's choices are shown
  return {
    /** The server's choices take the place of the plain ones, but never under a finger that has already chosen. */
    offer(own, plain) {
      isOwn = own.length > 0 && (isOwn || !touched);
      return isOwn ? own : plain;
    },
    /** Choices that are gone do not count any more. */
    for(swaps) {
      picked = new Set(swaps.map(({ id }) => id).filter(id => picked.has(id)));
      if (!picked.size && !touched && swaps.length) picked.add(swaps[0].id);
      return picked;
    },
    toggle(id) {
      touched = true;
      if (!picked.delete(id)) picked.add(id);
    },
    forget() { picked = new Set(); touched = isOwn = false; },
  };
}

/** onChange(saves) hears of every change, and once at the start. */
export function swapCard(swaps, picks, onChange) {
  if (!swaps.length) return null;
  const total = el('strong', { class: 'habit-freed' });
  const chips = swaps.map(({ id, label, saves, named }, i) => {
    const chip = button({ label: named ? label + ' · ' + rupees(saves) : label, picture: 'check', className: 'habit-swap',
      onClick: () => { picks.toggle(id); draw(); } });
    chip.setAttribute('id', 'habit-swap-' + i);
    return chip;
  });
  function draw() {
    const picked = picks.for(swaps);
    chips.forEach((chip, i) => chip.setAttribute('aria-pressed', String(picked.has(swaps[i].id))));
    const saves = sum(swaps, picked);
    total.replaceChildren(saves ? words('monthly', { amount: rupees(saves) }) : rupees(0));
    onChange(saves);
  }
  draw();
  return box('habit-card navy', el('h3', {}, words('change')), box('habit-swaps', ...chips),
    el('div', { class: 'habit-sum', role: 'status' }, el('small', {}, words('picked')), total));
}
