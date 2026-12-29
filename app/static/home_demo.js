// The live example at the top of Home. Three short stories, one after another. Every amount is made up, and nothing is asked of the server.
import { el, icon } from './dom.js';
import { rupees } from './format.js';
import { replay } from './home_motion.js';
import { t } from './i18n.js';

export const KEPT = 315; // one Swiggy order a week
const SPENT = [40, 420];
const WEEK = 990;
const LEFT = 6500;
const PRICE = 4000;

// What is tapped, what is said, the ticks, the stamp, the lines (name, what it is, amount) and the last line.
const STORIES = [
  { key: 'write', name: 'home_demo_write', said: 'home_write_said', understood: 'home_understood', stamp: 'home_saved',
    lines: [['home_chai', 'cat_chai_snacks', SPENT[0]], ['home_swiggy', 'cat_eating_out', SPENT[1]]], total: ['today', SPENT[0] + SPENT[1]] },
  { key: 'save', name: 'home_demo_save', said: 'home_demo_save', understood: 'home_looked', stamp: 'home_every_week',
    lines: [['home_this_week', null, WEEK], ['home_one_less', null, WEEK - KEPT]], total: ['home_keep', KEPT] },
  { key: 'buy', name: 'buy_open', said: 'home_buy_said', understood: 'home_understood_buy', stamp: 'home_you_decide',
    lines: [['buy_now', null, LEFT], ['home_headphones', null, PRICE]], total: ['buy_after', LEFT - PRICE] },
];

export const numbered = (node, n) => { node.style.setProperty('--n', n); return node; };
export const wave = () => el('span', { class: 'home-wave', 'aria-hidden': 'true' }, ...Array.from({ length: 6 }, () => el('i')));

const sentence = (words) => el('span', {}, ...`“${words}”`.split(' ').flatMap((word, n) => [numbered(el('span', { class: 'word' }, word), n), ' ']));
const line = ([name, about, amount]) => el('li', {}, el('span', {}, t(name), about && el('small', {}, t(about))), el('b', {}, rupees(amount)));

const panel = ({ said, understood, stamp, lines, total: [name, amount] }) => el('div', { class: 'home-panel' },
  el('p', { class: 'home-said' }, wave(), sentence(t(said))),
  el('ul', { class: 'home-ticks' }, ...['home_heard', understood, 'home_checked'].map((word, n) => numbered(el('li', {}, icon('check'), t(word)), n))),
  el('ul', { class: 'home-slip' },
    el('li', { class: 'home-slip-head' }, el('b', {}, t('home_book')), el('span', { class: 'home-stamp' }, t(stamp))),
    ...lines.map(line), el('li', { class: 'home-slip-total' }, el('span', {}, t(name)), el('b', {}, rupees(amount)))));

/** All stories lie on top of each other, so the card is as high as the highest and the page never jumps. */
export function demo() {
  const panels = STORIES.map(panel);
  const chips = STORIES.map(({ key, name }, n) => {
    const chip = el('button', { id: `home-demo-${key}`, type: 'button', class: 'home-chip' }, t(name));
    chip.addEventListener('click', () => play(n));
    return chip;
  });
  function play(chosen) {
    panels.forEach((one, n) => one.classList.toggle('on', n === chosen));
    chips.forEach((one, n) => one.setAttribute('aria-pressed', String(n === chosen)));
    replay(panels[chosen]);
  }
  // The story itself is the clock: it stops out of sight, and when it ends the next one begins.
  panels.forEach((one, n) => one.addEventListener('animationend', ({ animationName, target }) => {
    if (animationName === 'home-story' && target === one) play((n + 1) % panels.length);
  }));
  play(0);
  return el('div', { class: 'home-navy home-demo scene' }, el('div', { class: 'home-chips' }, ...chips), el('div', { class: 'home-panels' }, ...panels));
}
