// "Home": what the app does, shown rather than told, and a way into every part of it.
import { byId, el, icon } from './dom.js';
import { rupees } from './format.js';
import { action } from './goalpage.js';
import { demo, numbered } from './home_demo.js';
import { watch } from './home_motion.js';
import { fillingPot, swaps } from './home_play.js';
import { fill, t } from './i18n.js';
import { htmlLang, LANGUAGES } from './languages.js';
import { addView, onView, takeStep, turnTo } from './views.js';

// Name, picture, and where the one line about it is found.
const PLACES = [['habits', 'hpage_title', 'habits'], ['goals', 'goals_title', 'savings'], ['chat', 'chat_menu', 'chat'],
  ['buy', 'buy_open', 'coins'], ['week', 'this_week', 'week'], ['month', 'menu_month', 'month'],
  ['bill', 'goals_bill', 'camera'], ['statement', 'goals_statement', 'statement']];
const FILES = { pdf: 'PDF', excel: 'Excel', csv: 'CSV' };
// Which of the Sarvam models does what.
const MODELS = [['hears', 'Saaras'], ['understands', 'Gemma 4'], ['checks', 'Prism'], ['reads', 'Document AI'],
  ['steps', 'Sarvam 105B'], ['speaks', 'Bulbul']];
const RISE = { from: 260, to: 990 };

const words = (key) => t(`home_${key}`);

const hero = (jobs) => el('header', { class: 'home-hero' },
  el('div', { class: 'home-hello' },
    el('h2', { id: 'home-heading', class: 'home-headline', tabindex: -1 }, el('span', {}, words('title')), ' ', el('span', { class: 'home-mark' }, words('title_save'))),
    el('p', {}, words('intro')),
    el('div', { class: 'home-start' }, action('home-speak', 'button home-main', jobs.speak, icon('mic'), words('speak')),
      action('home-example', 'button', jobs.example, t('hpage_example')))),
  demo());

const needs = (name, about, verdict) => el('li', {}, el('span', {}, name, el('small', {}, about)), el('b', {}, verdict));

const never = () => el('section', { class: 'home-never scene' },
  el('span', { class: 'home-safe' }, words('never')), el('h3', {}, words('never_title')),
  el('ul', {}, needs(words('needs'), words('needs_text'), words('left_alone')),
    needs(words('swiggy'), fill('home_rise', { from: rupees(RISE.from), to: rupees(RISE.to) }), words('worth'))));

const thinking = () => el('section', { class: 'home-ai scene' }, el('h3', {}, words('ai')), el('p', {}, words('ai_text')),
  el('ul', {}, ...MODELS.map(([job, model], n) => numbered(el('li', {}, fill('home_ai_' + job, { model })), n))));

function place([key, name, picture], jobs) {
  return el('li', {}, action('home-' + key, 'home-place', jobs[key], icon(picture),
    el('span', {}, el('strong', {}, t(name)), el('small', {}, fill(`home_${key}_text`, FILES))), icon('right')));
}

const everything = (jobs) => [
  el('h3', { class: 'home-all' }, words('all')),
  el('ul', { class: 'home-places scene' }, ...PLACES.map((one, n) => numbered(place(one, jobs), n)),
    numbered(el('li', {}, action('home-pay', 'home-place home-soon', jobs.pay, icon('soon'),
      el('span', {}, el('strong', {}, t('pay_soon')), el('small', {}, t('pay_title'))), icon('right'))), PLACES.length)),
  el('h3', { class: 'home-all' }, fill('home_languages', { count: LANGUAGES.length })),
  action('home-language', 'home-tongues scene', jobs.language, ...LANGUAGES.map(({ code, name }, n) => numbered(el('span', { lang: htmlLang(code) }, name), n))),
  el('p', { class: 'home-note' }, words('made_up'), ' ', words('guest')),
];

export function createHome(jobs) {
  const root = byId('home');
  let drawn = null; // the language it was drawn in
  let stop = () => {};

  function draw() {
    stop();
    root.replaceChildren(el('div', { class: 'home-page' }, hero(jobs),
      el('div', { class: 'home-cards' }, swaps(), fillingPot(), never(), thinking()), ...everything(jobs)));
    drawn = t('home_title');
    stop = watch(root);
  }

  function show() {
    turnTo('home');
    draw();
    window.scrollTo(0, 0);
    byId('home-heading').focus({ preventScroll: true });
  }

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
