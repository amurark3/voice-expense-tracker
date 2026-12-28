// "Home": what the app does, shown rather than told, and a way into every part of it.
import { byId, el, icon } from './dom.js';
import { rupees } from './format.js';
import { action, pot } from './goalpage.js';
import { fill, t } from './i18n.js';
import { htmlLang, LANGUAGES } from './languages.js';
import { addView, onView, takeStep, turnTo } from './views.js';

// Name, picture, and where the one line about it is found.
const PLACES = [['habits', 'hpage_title', 'habits'], ['goals', 'goals_title', 'savings'], ['chat', 'chat_menu', 'chat'],
  ['buy', 'buy_open', 'coins'], ['week', 'this_week', 'week'], ['month', 'menu_month', 'month'],
  ['bill', 'goals_bill', 'camera'], ['statement', 'goals_statement', 'statement']];
const FILES = { pdf: 'PDF', excel: 'Excel', csv: 'CSV' };
const WEEKS = [260, 260, 930, 990];

const words = (key) => t(`home_${key}`);
const box = (style, ...items) => el('div', { class: style }, ...items);

/** One sentence that is heard word by word, and written down line by line. */
function ledger() {
  const lines = [['chai', 40], ['auto', 120]];
  const said = lines.map(([name, amount]) => `${words(name)} ${amount}`).join(', ');
  const row = (name, amount, style) => el('li', { class: style }, el('span', {}, name), el('span', { class: 'amount' }, rupees(amount)));
  return el('div', { class: 'home-ledger scene', role: 'img', 'aria-label': `“${said}”` },
    el('p', { class: 'spoken' }, icon('mic'), el('span', {}, ...said.split(' ').flatMap((word) => [el('span', { class: 'word' }, word), ' ']))),
    el('ul', { class: 'written' }, ...lines.map(([name, amount]) => row(words(name), amount)), row(t('today'), 160, 'example-total')));
}

const voice = () => box('home-voice', box('home-rings', icon('mic')), box('home-wave', ...Array.from({ length: 13 }, () => el('i'))));
const bars = () => box('home-bars', ...WEEKS.map((amount) => box('home-bar', el('small', {}, rupees(amount)), el('i'))));
const jar = () => box('home-jar', pot({ saved: 18000, target: 30000 }, 7000), el('strong', {}, '+ ' + rupees(315)), el('span', {}, words('trip')));

const step = (key, picture) => el('li', { class: 'scene' }, el('div', { class: 'home-picture', 'aria-hidden': 'true' }, picture),
  box('home-words', el('h4', {}, words(key)), el('p', {}, words(key + '_text'))));

function place([key, name, picture], jobs) {
  return el('li', {}, action('home-' + key, 'home-place', jobs[key], icon(picture),
    el('span', {}, el('strong', {}, t(name)), el('small', {}, fill(`home_${key}_text`, FILES))), icon('right')));
}

/** Each scene plays once, when it comes into sight. */
function watch(root) {
  const seen = new IntersectionObserver((entries) => {
    for (const { isIntersecting, target } of entries) {
      if (!isIntersecting) continue;
      target.classList.add('seen');
      seen.unobserve(target);
    }
  }, { threshold: 0.3 });
  root.querySelectorAll('.scene').forEach((scene) => seen.observe(scene));
  return () => seen.disconnect();
}

export function createHome(jobs) {
  const root = byId('home');
  let drawn = null; // the language it was drawn in
  let stop = () => {};

  function draw() {
    stop();
    root.replaceChildren(
      el('header', { class: 'cover' }, box('home-hello', el('h2', { id: 'home-heading', tabindex: -1 }, words('title')), el('p', {}, words('intro')),
        box('home-start', action('home-speak', 'button home-main', jobs.speak, icon('mic'), words('speak')),
          action('home-example', 'button on-cover', jobs.example, t('hpage_example')))), ledger()),
      box('home-paper', el('h3', {}, words('how')),
        el('ol', { class: 'home-steps' }, step('say', voice()), step('see', bars()), step('save', jar())),
        el('p', { class: 'home-note' }, words('made_up')),
        el('h3', {}, words('all')),
        el('ul', { class: 'home-places scene' }, ...PLACES.map((one) => place(one, jobs))),
        action('home-pay', 'home-soon', jobs.pay, el('strong', {}, t('pay_soon')), el('span', {}, t('pay_title')), icon('right')),
        el('h3', {}, fill('home_languages', { count: LANGUAGES.length })),
        action('home-language', 'home-tongues scene', jobs.language, ...LANGUAGES.map(({ code, name }) => el('span', { lang: htmlLang(code) }, name))),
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
