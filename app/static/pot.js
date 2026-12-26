// The money box: a clay pot in ink and stitches, as full as the part of the goal that is in it.
import { byId } from './dom.js';
import { recall, remember } from './memory.js';

const SEEN = 'savings_seen'; // how full it was when it was last looked at
const MOST_COINS = 3; // as many as the drawing has
let count = 0;

const setLevel = (pot, part) => pot.style.setProperty('--level', part);

function newPot() {
  const pot = byId('pot').content.firstElementChild.cloneNode(true);
  // Each pot needs a shape of its own to be cut to.
  count += 1;
  pot.querySelector('clipPath').id = `pot-shape-${count}`;
  pot.querySelector('.pot-inside').setAttribute('clip-path', `url(#pot-shape-${count})`);
  return pot;
}

/** What has come in since the pot was last looked at: { from, coins }, or null. days: those that are over. */
export function sinceLastLook({ first, part, days }) {
  const kept = days.filter((day) => day.kept).length;
  const [start, from, before] = (recall(SEEN) ?? '').split('|');
  remember(SEEN, [first, part, kept].join('|'));
  if (start !== first || Number(before) >= kept) return null;
  return { from: Number(from), coins: Math.min(MOST_COINS, kept - Number(before)) };
}

/** news: from sinceLastLook(), when it should be seen to fill. */
export function drawPot(place, part, news = null) {
  const pot = place.querySelector('svg') ?? newPot();
  if (!pot.isConnected) place.replaceChildren(pot);
  pot.classList.toggle('full', part >= 1);
  if (!news) {
    setLevel(pot, part);
    return;
  }
  setLevel(pot, news.from);
  pot.dataset.coins = news.coins;
  // The next frame, so that the rise from the old level is seen.
  requestAnimationFrame(() => requestAnimationFrame(() => {
    pot.style.setProperty('--wait', `${news.coins * 350}ms`);
    setLevel(pot, part);
  }));
}
