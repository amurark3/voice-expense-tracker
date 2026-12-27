import { byId, el } from './dom.js';
import { pot } from './goalpage.js';
import { fill, t } from './i18n.js';
import { readPayment } from './paymessage.js';
import { addView, onView, takeStep, turnTo } from './views.js';

const link = location.origin + '/#pay=';
const closed = location.origin + '/#paid';
const word = 'debited';
const apps = 'Google Pay, PhonePe, Paytm';
const names = { word, apps, input: 'Shortcut Input', encode: 'URL Encode', open: 'Open URLs',
  shortcut: 'Shortcuts → Automation → Message', run: 'Run Immediately', url: 'URL',
  trigger: 'App → ' + apps + ' → Is Closed', macro: 'MacroDroid', web: 'Open Website',
  chrome: 'Chrome', install: 'Install app', book: 'Bahi Khata' };

function action(id, title, job, style = 'button') {
  const button = el('button', { type: 'button', class: style, id: 'pay-' + id }, title);
  button.addEventListener('click', job);
  return button;
}

function copy(key, value) {
  const label = t(key === 'word' ? 'pay_copy' : 'copy_link');
  const text = el('code', { dir: 'ltr' }, value);
  const button = action('copy-' + key, label, async () => {
    try {
      await navigator.clipboard.writeText(value);
      button.textContent = t('copied');
    } catch {
      const selection = window.getSelection();
      selection.selectAllChildren(text);
      byId('pay-copy-status').textContent = t('pay_manual');
    }
  });
  button.setAttribute('aria-label', label + ' · ' + value);
  return el('div', { class: 'pay-copy' }, text, button);
}

function steps(iphone) {
  const step = (key, control) => el('li', {}, fill('pay_' + key, names), control);
  const first = iphone ? [step('shortcuts', copy('word', word)), step('url', copy('link', link)), step('open')]
    : [step('macro', copy('word', word)), step('website', copy('link', link))];
  const second = iphone ? [step('closed'), step('launch', copy('close', closed))]
    : [step('install'), step('share')];
  return el('div', { class: 'pay-steps' },
    el('section', {}, el('h3', {}, t('pay_message')), el('ol', {}, ...first)),
    el('section', {}, el('h3', {}, t(iphone ? 'pay_app' : 'pay_picture')), el('ol', {}, ...second)));
}

export function guide(prompt) {
  const page = byId('pay');
  let iphone = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
    (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
  const sample = () => prompt({ ...readPayment('Rs.250 debited to Chaayos via UPI'), sample: true });
  function draw() {
    const apple = action('iphone', 'iPhone', () => choose(true));
    const android = action('android', 'Android', () => choose(false));
    const instructions = el('div');
    function choose(value) {
      iphone = value;
      apple.setAttribute('aria-pressed', String(value));
      android.setAttribute('aria-pressed', String(!value));
      instructions.replaceChildren(steps(value));
    }
    choose(iphone);
    page.replaceChildren(el('header', { class: 'cover' }, pot({ saved: 0, target: 1 }),
      el('h2', { id: 'pay-heading', tabindex: -1 }, t('pay_title')), el('p', {}, t('pay_intro')),
      action('try', t('pay_try'), sample, 'button on-cover')),
    el('div', { class: 'pay-paper' }, el('div', { class: 'pay-platform' }, apple, android),
      el('p', { class: 'pay-note' }, t('pay_notice')), instructions,
      el('p', { class: 'unseen', role: 'status', id: 'pay-copy-status' })));
  }
  function show() {
    turnTo('pay');
    draw();
    window.scrollTo(0, 0);
    byId('pay-heading').focus({ preventScroll: true });
  }
  addView('pay', { show, isState: s => s?.view === 'pay' });
  onView(name => { page.hidden = name !== 'pay'; });
  return { draw, open() { takeStep({ view: 'pay' }); show(); } };
}
