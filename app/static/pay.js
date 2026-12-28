// "Coming soon": what reading payment messages and mail will be and do. Nothing here works yet, so nothing can be tapped.
import { byId, el } from './dom.js';
import { pot } from './goalpage.js';
import { t } from './i18n.js';
import { addView, onView, takeStep, turnTo } from './views.js';

const PARTS = ['messages', 'mail', 'choice', 'until'];

function draw() {
  byId('pay').replaceChildren(
    el('header', { class: 'cover' }, pot({ saved: 0, target: 1 }), el('p', { class: 'pay-soon' }, t('pay_soon')),
      el('h2', { id: 'pay-heading', tabindex: -1 }, t('pay_title')), el('p', {}, t('pay_intro'))),
    el('div', { class: 'pay-paper' }, ...PARTS.map(key =>
      el('section', {}, el('h3', {}, t(`pay_${key}`)), el('p', {}, t(`pay_${key}_text`))))));
}

function show() {
  turnTo('pay');
  draw();
  window.scrollTo(0, 0);
  byId('pay-heading').focus({ preventScroll: true });
}

/** The iPhone shortcut of an earlier version still puts a bank message into the address. It must not stay there. */
function cleanAddress() {
  if (window.location.hash.startsWith('#pay=')) {
    window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search);
  }
}

export function connectPay() {
  cleanAddress();
  window.addEventListener('hashchange', cleanAddress);
  addView('pay', { show, isState: state => state?.view === 'pay' });
  onView(name => { byId('pay').hidden = name !== 'pay'; });
  return { redraw() { if (!byId('pay').hidden) draw(); }, open() { takeStep({ view: 'pay' }); show(); } };
}
