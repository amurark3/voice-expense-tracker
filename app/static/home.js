// "Home": what the app does, shown rather than told, and a way into every part of it.
import { byId, el, icon } from './dom.js';
import { rupees } from './format.js';
import { action } from './goalpage.js';
import { isStill, repeat, setStill, watch } from './home_motion.js';
import { bars, jar, KEPT, ledger, numbered, piles, streams, voice, YEAR } from './home_pictures.js';
import { fill, language, t } from './i18n.js';
import { htmlLang, LANGUAGES } from './languages.js';
import { addView, onView, takeStep, turnTo } from './views.js';

// Name, picture, and where the one line about it is found.
const PLACES = [['habits', 'hpage_title', 'habits'], ['goals', 'goals_title', 'savings'], ['chat', 'chat_menu', 'chat'],
  ['buy', 'buy_open', 'coins'], ['week', 'this_week', 'week'], ['month', 'menu_month', 'month'],
  ['bill', 'goals_bill', 'camera'], ['statement', 'goals_statement', 'statement']];
const FILES = { pdf: 'PDF', excel: 'Excel', csv: 'CSV' };

const words = (key) => t(`home_${key}`);
const box = (style, ...items) => el('div', { class: style }, ...items);

const step = (key, picture) => el('li', { class: 'scene' }, el('div', { class: 'home-picture', 'aria-hidden': 'true' }, picture),
  box('home-words', el('h4', {}, words(key)), el('p', {}, words(key + '_text'))));

function place([key, name, picture], jobs) {
  return el('li', {}, action('home-' + key, 'home-place', jobs[key], icon(picture),
    el('span', {}, el('strong', {}, t(name)), el('small', {}, fill(`home_${key}_text`, FILES))), icon('right')));
}

/** A larger picture with a heading and one line about it. */
const story = (key, heading, picture, values = {}) => el('section', { class: 'home-story scene' }, el('h3', {}, heading),
  el('p', {}, fill(`home_${key}_text`, values)), el('div', { class: 'home-picture', 'aria-hidden': 'true' }, picture));

export function createHome(jobs) {
  const root = byId('home');
  let drawn = null; // the language it was drawn in
  let stop = () => {};
  let hearing = null; // the sentence at the top

  /** Stops the pictures, or lets them move again. */
  function motion() {
    const node = action('home-motion', 'home-motion', () => { setStill(root, !root.classList.contains('still')); name(); });
    const name = () => {
      const still = root.classList.contains('still');
      node.replaceChildren(icon(still ? 'play' : 'stop'), el('span', {}, words(still ? 'play' : 'pause')));
    };
    name();
    return node;
  }

  function draw() {
    stop();
    root.classList.toggle('still', isStill());
    hearing = ledger(language());
    root.replaceChildren(
      el('header', { class: 'cover' }, box('home-hello', el('h2', { id: 'home-heading', tabindex: -1 }, words('title')), el('p', {}, words('intro')),
        box('home-start', action('home-speak', 'button home-main', jobs.speak, icon('mic'), words('speak')),
          action('home-example', 'button on-cover', jobs.example, t('hpage_example')))), hearing.node),
      box('home-paper', box('home-line', el('h3', {}, words('how')), motion()),
        el('ol', { class: 'home-steps' }, step('say', voice()), step('see', bars()), step('save', jar())),
        box('home-stories', story('streams', t('by_category'), streams()),
          story('piles', words('piles'), piles(), { week: rupees(KEPT), year: rupees(YEAR) })),
        el('p', { class: 'home-note' }, words('made_up')),
        el('h3', {}, words('all')),
        el('ul', { class: 'home-places scene' }, ...PLACES.map((one, n) => numbered(place(one, jobs), n))),
        action('home-pay', 'home-soon', jobs.pay, el('strong', {}, t('pay_soon')), el('span', {}, t('pay_title')), icon('right')),
        el('h3', {}, fill('home_languages', { count: LANGUAGES.length })),
        action('home-language', 'home-tongues scene', jobs.language, ...LANGUAGES.map(({ code, name }, n) => numbered(el('span', { lang: htmlLang(code) }, name), n))),
        el('p', { class: 'home-note' }, words('guest'))));
    drawn = t('home_title');
    stop = watch(root);
  }

  function show() {
    turnTo('home');
    draw();
    window.scrollTo(0, 0);
    byId('home-heading').focus({ preventScroll: true });
  }

  repeat(root, (picture) => { if (picture.classList.contains('home-hearing')) hearing.next(); });
  addView('home', { show, isState: (state) => state?.view === 'home' });
  onView((name) => {
    root.hidden = name !== 'home';
    if (root.hidden) stop();
  });
  return {
    redraw() { if (!root.hidden && drawn !== t('home_title')) draw(); },
    open() {
      if (!root.hidden) return window.scrollTo(0, 0);
      takeStep({ view: 'home' });
      show();
    },
  };
}
