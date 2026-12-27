// "After you pay": how the phone can bring payments here by itself. Names of other apps stay as their screens write them.
import { byId, el } from './dom.js';
import { pot } from './goalpage.js';
import { fill, t } from './i18n.js';
import { canInstall, install } from './payapp.js';
import { askAgain, leftOut } from './paymemory.js';
import { at, press } from './paysheet.js';
import { addView, onView, takeStep, turnTo } from './views.js';

const SHORTCUT = '/static/bahi-khata-payments.shortcut';
const PICTURE = '/static/after-you-pay.svg'; // Made by tools/qr.swift
const WORD = 'Rs';
const NAMES = { word: WORD, others: 'INR / ₹', app: 'Shortcuts', automation: 'Automation', message: 'Message', contains: 'Message Contains',
  run: 'Run Immediately', next: 'Next', shortcut: 'Bahi Khata Payments', add: 'Add Shortcut', email: 'Email', trigger: 'App',
  closed: 'Is Closed', open: 'Open URLs', macro: 'MacroDroid', notification: 'Notification Received', web: 'Open Website' };
const isApple = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
  (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
const isAndroid = /Android/.test(navigator.userAgent);

function copy(key, value) {
  const label = t(key === 'word' ? 'pay_copy' : 'copy_link');
  const text = el('code', { dir: 'ltr' }, value);
  const button = press('copy-' + key, label, async () => {
    try {
      await navigator.clipboard.writeText(value);
      button.textContent = at('copy-status').textContent = t('copied');
    } catch {
      window.getSelection().selectAllChildren(text);
      at('copy-status').textContent = t('pay_manual');
    }
  });
  button.setAttribute('aria-label', label + ' · ' + value);
  return el('div', { class: 'pay-copy' }, text, button);
}

const step = (key, more) => el('li', {}, fill('pay_' + key, NAMES), more);
const part = (key, ...inside) => el('section', {}, el('h3', {}, t(`pay_${key}`)), ...inside);
const other = () => el('p', { class: 'pay-note' }, fill('pay_others', NAMES)); // Many banks never write Rs.
const steps = (...list) => el('ol', {}, ...list);
const page = path => location.origin + path;

function iphone() {
  const get = el('a', { id: 'pay-get', class: 'button primary', href: SHORTCUT, download: 'Bahi Khata Payments.shortcut' }, t('pay_get'));
  return [part('when_message', steps(step('step_get', get), step('step_automation'), step('step_word', copy('word', WORD)),
    step('step_run'), step('step_unlock')), other(), el('p', { class: 'pay-note' }, t('pay_browser')), el('p', { class: 'pay-note' }, fill('pay_email', NAMES))),
  part('when_none', steps(step('step_closed'), step('step_link', copy('close', page('/#paid')))))];
}

function android() {
  const button = canInstall() ? press('install', t('pay_install'), () => install(draw), 'button primary') : null;
  return [part('when_message', steps(step('step_macro'), step('step_notice', copy('word', WORD)), step('step_web', copy('link', page('/#pay=')))), other()),
    part('when_picture', steps(step('step_install', button), step('step_share')))];
}

let choice = !isAndroid;
let sample;

function chooser(instructions) {
  const buttons = [['iPhone', true], ['Android', false]].map(([name, value]) =>
    press(name.toLowerCase(), name, () => { choice = value; paint(); }));
  function paint() {
    buttons.forEach((node, i) => node.setAttribute('aria-pressed', String(choice === (i === 0))));
    instructions.replaceChildren(...(choice ? iphone() : android()));
  }
  paint();
  return el('div', { class: 'pay-platform' }, ...buttons);
}

function muted() {
  const count = leftOut();
  return count ? el('p', { class: 'pay-note' }, fill('pay_muted', { count }), ' ',
    press('again', t('pay_unmute'), () => { askAgain(); draw(); }, 'pot-link')) : null;
}

function draw() {
  const instructions = el('div', { class: 'pay-steps' });
  // A phone that shows this page has no use for a picture to point a phone at.
  const scan = isApple || isAndroid ? null : el('figure', { class: 'pay-scan' },
    el('img', { src: PICTURE, alt: '', width: 148, height: 148 }), el('figcaption', {}, t('pay_scan')));
  byId('pay').replaceChildren(el('header', { class: 'cover' }, pot({ saved: 0, target: 1 }),
    el('h2', { id: 'pay-heading', tabindex: -1 }, t('pay_title')), el('p', {}, t('pay_intro')),
    press('try', t('pay_try'), () => sample(), 'button on-cover')),
  ...[el('div', { class: 'pay-paper' }, scan, chooser(instructions), instructions, el('p', { class: 'pay-note' }, t('pay_private')),
    el('p', { class: 'pay-note' }, t('pay_differ')), muted(), el('p', { class: 'unseen', role: 'status', id: 'pay-copy-status' }))]);
}

export function guide(onSample) {
  sample = onSample;
  function show() {
    turnTo('pay');
    draw();
    window.scrollTo(0, 0);
    byId('pay-heading').focus({ preventScroll: true });
  }
  addView('pay', { show, isState: state => state?.view === 'pay' });
  onView(name => { byId('pay').hidden = name !== 'pay'; });
  return { draw: () => { if (!byId('pay').hidden) draw(); }, open() { takeStep({ view: 'pay' }); show(); } };
}
