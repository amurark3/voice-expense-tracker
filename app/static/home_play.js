// Two cards on Home that can be tried: small changes and what they come to in a year, and a pot that fills.
import { byId, el, icon } from './dom.js';
import { rupees } from './format.js';
import { action, pot } from './goalpage.js';
import { KEPT } from './home_demo.js';
import { gliding } from './home_motion.js';
import { fill, t } from './i18n.js';

// What each change keeps in a year. One order less a week, two rides less a week, one subscription less a month.
const SWAPS = [['order', KEPT * 52], ['ride', 120 * 52], ['stream', 470 * 12]];
const MOST = SWAPS.reduce((sum, [, year]) => sum + year, 0);
const POT = { saved: 18500, target: 50000 };
// Where the lines begin and end in the picture, in hundredths.
const START = 94;
const USUAL = 58;
const TOP = 10;

const words = (key) => t(`home_${key}`);
/** What is seen may glide; what is read aloud is only the last value. */
const figure = () => ({ seen: el('strong', { class: 'home-figure', 'aria-hidden': 'true' }), told: el('span', { class: 'unseen', role: 'status' }) });
export const head = (key, ...side) => el('div', { class: 'home-card-head' }, el('div', {}, el('h3', {}, words(key)), el('p', {}, words(key + '_text'))), ...side);

function svg(tag, attributes, ...children) {
  const node = document.createElementNS(byId('icon-mic').content.firstElementChild.namespaceURI, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  node.append(...children);
  return node;
}

export function swaps() {
  const { seen, told } = figure();
  const usual = svg('line', { class: 'usual', x1: 0, y1: START, x2: 100, y2: USUAL });
  const changed = svg('line', { class: 'changed', x1: 0, y1: START, x2: 100, y2: USUAL });
  const chart = el('div', { class: 'home-line', 'aria-hidden': 'true' },
    svg('svg', { viewBox: '0 0 100 100', preserveAspectRatio: 'none' }, usual, changed), el('i'));
  const glide = gliding(SWAPS[0][1], (year) => {
    const end = USUAL - (USUAL - TOP) * (year / MOST);
    seen.textContent = rupees(Math.round(year));
    changed.setAttribute('y2', end);
    chart.style.setProperty('--end', end);
  });
  const chips = SWAPS.map(([key], n) => action(`home-swap-${key}`, 'home-chip', (chip) => {
    chip.setAttribute('aria-pressed', String(chip.getAttribute('aria-pressed') !== 'true'));
    count();
  }, icon('check'), el('span', {}, words('swap_' + key))));
  function count() {
    const year = SWAPS.reduce((sum, [, amount], n) => sum + (chips[n].getAttribute('aria-pressed') === 'true' ? amount : 0), 0);
    glide(year);
    told.textContent = `${rupees(year)} ${words('year')}`;
  }
  chips.forEach((chip, n) => chip.setAttribute('aria-pressed', String(n === 0)));
  return el('section', { class: 'home-navy home-swaps scene' },
    head('swaps', el('p', { class: 'home-year' }, seen, ' ', words('year'), told)),
    el('div', { class: 'home-chips' }, ...chips), chart,
    el('p', { class: 'home-legend' }, el('span', {}, words('as_now')), el('span', {}, t('hpage_less'))));
}

export function fillingPot() {
  let { saved } = POT;
  const { seen, told } = figure();
  const picture = el('div', { class: 'home-jar', 'aria-hidden': 'true' }, pot(POT));
  const meter = el('div', { class: 'home-meter', 'aria-hidden': 'true' }, el('i'));
  const glide = gliding(saved, (sum) => {
    seen.textContent = rupees(Math.round(sum));
    meter.style.setProperty('--part', sum / POT.target);
  });
  const drop = action('home-drop', 'home-drop', () => {
    const before = saved;
    // Full: the next coin begins again.
    saved = saved >= POT.target ? POT.saved : Math.min(POT.target, saved + KEPT);
    picture.replaceChildren(pot({ ...POT, saved }, before), el('span', { class: 'home-plus' }, '+ ' + rupees(KEPT)));
    glide(saved);
    told.textContent = `${rupees(saved)} ${fill('home_of', { amount: rupees(POT.target) })}`;
  }, '+ ' + rupees(KEPT));
  return el('section', { class: 'home-sun scene' }, head('pot', drop),
    el('div', { class: 'home-pot' }, picture, el('div', {}, seen, told, el('p', {}, fill('home_of', { amount: rupees(POT.target) }), ' · ', words('trip')))), meter);
}
