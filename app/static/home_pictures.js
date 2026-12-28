// The moving pictures on Home. Every amount is made up, and the amounts agree with each other.
import { byId, el, icon } from './dom.js';
import { rupees } from './format.js';
import { pot } from './goalpage.js';
import { t } from './i18n.js';
import { htmlLang, LANGUAGES } from './languages.js';

const WEEKS = [260, 260, 930, 990];
export const KEPT = 315; // a week
export const YEAR = KEPT * 52;
const FOUR_WEEKS = 13; // a year holds this many
// "Tea" and "Auto" as each language says them: only the words of the chosen language are loaded.
const SAID = { 'hi-IN': ['चाय', 'ऑटो'], 'en-IN': ['Tea', 'Auto'], 'hi-Latn-IN': ['Chai', 'Auto'], 'bn-IN': ['চা', 'অটো'], 'mr-IN': ['चहा', 'रिक्षा'], 'te-IN': ['టీ', 'ఆటో'],
  'ta-IN': ['டீ', 'ஆட்டோ'], 'gu-IN': ['ચા', 'રિક્ષા'], 'kn-IN': ['ಚಹಾ', 'ಆಟೋ'], 'ml-IN': ['ചായ', 'ഓട്ടോ'], 'pa-IN': ['ਚਾਹ', 'ਆਟੋ'], 'od-IN': ['ଚା', 'ଅଟୋ'] };
// Where a month's money goes: name, amount, how thick its stream is, and where the stream leaves and arrives.
const STREAMS = [['cat_rent_society', 9000, 37, 44.9, 12.5], ['cat_groceries', 2900, 12, 55.8, 37.5],
  ['cat_eating_out', 1110, 5, 59.6, 62.5], ['home_trip', 1350, 6, 62, 87.5]];

const box = (style, ...items) => el('div', { class: style }, ...items);
const again = (style, ...items) => box(`${style} again`, ...items);
export const numbered = (node, n) => { node.style.setProperty('--n', n); return node; };

/** One sentence that is heard word by word, and written down line by line. next() says it in another language. */
export function ledger(code) {
  let turn = LANGUAGES.findIndex((one) => one.code === code);
  const tongue = el('p', { class: 'home-tongue' });
  const spoken = el('span', {});
  const names = [el('span', {}), el('span', {})];
  const amounts = [40, 120];
  const row = (name, amount, style) => el('li', { class: style }, name, el('span', { class: 'amount' }, rupees(amount)));
  const sentence = (said) => said.map((name, n) => `${name} ${amounts[n]}`).join(', ');
  function say({ code: spokenIn, name }) {
    const said = SAID[spokenIn];
    for (const node of [tongue, spoken, ...names]) node.lang = htmlLang(spokenIn);
    tongue.textContent = name;
    spoken.replaceChildren(...sentence(said).split(' ').flatMap((word, n) => [numbered(el('span', { class: 'word' }, word), n), ' ']));
    names.forEach((node, n) => { node.textContent = said[n]; });
  }
  say(LANGUAGES[turn]);
  const node = el('div', { class: 'home-ledger scene', role: 'img', 'aria-label': `“${sentence(SAID[code])}”` },
    again('home-hearing', tongue, el('p', { class: 'spoken' }, icon('mic'), spoken),
      el('ul', { class: 'written' }, ...names.map((name, n) => row(name, amounts[n])), row(el('span', {}, t('today')), 160, 'example-total'))));
  return { node, next() { turn = (turn + 1) % LANGUAGES.length; say(LANGUAGES[turn]); } };
}

export const voice = () => box('home-voice', box('home-rings', icon('mic')), box('home-wave', ...Array.from({ length: 13 }, () => el('i'))));
export const bars = () => again('home-bars', ...WEEKS.map((amount) => box('home-bar', el('small', {}, rupees(amount)), el('i'))));
export const jar = () => again('home-jar', pot({ saved: 18000, target: 30000 }, 7000), el('strong', {}, '+ ' + rupees(KEPT)), el('span', {}, t('home_trip')));

function svg(tag, attributes, ...children) {
  const node = document.createElementNS(byId('icon-mic').content.firstElementChild.namespaceURI, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

/** A month's money runs from the left into what it was spent on, and a part of it into the goal. */
export function streams() {
  const paths = STREAMS.flatMap(([, , width, from, to]) => ['stream', 'coins'].map((style) =>
    svg('path', { class: style, d: `M0 ${from}C50 ${from} 50 ${to} 100 ${to}`, ...(style === 'stream' && { 'stroke-width': width }) })));
  return box('home-streams',
    box('home-source', el('span', {}, t('menu_month')), el('strong', {}, rupees(STREAMS.reduce((sum, [, amount]) => sum + amount, 0)))),
    svg('svg', { viewBox: '0 0 100 100', preserveAspectRatio: 'none' }, ...paths),
    el('ul', {}, ...STREAMS.map(([name, amount]) => el('li', {}, el('span', {}, t(name)), el('strong', {}, rupees(amount))))));
}

/** The same small amount every week, as piles of coins: one pile for every four weeks. */
export const piles = () => again('home-piles', ...Array.from({ length: FOUR_WEEKS }, (_, i) => numbered(
  box('home-pile', [3, 7, 12].includes(i) ? el('small', {}, rupees(KEPT * 4 * (i + 1))) : null, el('i')), i + 1)));
