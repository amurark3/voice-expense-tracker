// Starts the page and connects its parts.
import { getWeek, setLanguage } from './api.js';
import { byId, icon, placeIcons } from './dom.js';
import { createEntrySheet } from './entry.js';
import { language, loadWords, t, useWords } from './i18n.js';
import { drawMic, setMic } from './mic.js';
import { drawLanguages, lockLanguages } from './picker.js';
import { closeSheet, openSheet, setUpSheets } from './sheets.js';
import { drawSlip, setToday } from './slip.js';
import { createTalk } from './talk.js';
import { drawWeek, focusEntry } from './week.js';

const REMEMBERED = 'language'; // only so that a visit without internet can explain itself
let week = null;
let asked = 0;

const today = () => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });
const withoutList = () => ({ today: today(), total: 0, categories: [], entries: [], customs: [], question: null });

const talk = createTalk({ refresh, openAdd, openEntry, onNoVisitor: showPicker });
const sheet = createEntrySheet({
  onDone: (result) => {
    talk.savedByHand(result);
    refresh();
  },
  onFailed: (code) => {
    if (code === 'no_visitor') {
      closeSheet('entry-sheet');
      showPicker();
    } else refresh();
  },
});

function openAdd() {
  sheet.open(null, week ?? withoutList());
}

function openEntry(entry) {
  // The slip may hold an older version than the list.
  sheet.open(week.entries.find((one) => one.id === entry.id) ?? entry, week);
  byId('entry-sheet').addEventListener('close', () => focusEntry(entry.id), { once: true });
}

function draw() {
  drawWeek(week, openEntry);
  drawSlip();
  drawMic();
}

/** Reloads the list. Only the newest reply counts, and the old list stays when there is none. */
async function refresh() {
  asked += 1;
  const mine = asked;
  let latest;
  try {
    latest = await getWeek();
  } catch {
    return false;
  }
  if (mine !== asked) return true;
  if (!latest.language) {
    showPicker();
    return true;
  }
  week = latest;
  setToday(week.today);
  drawWeek(week, openEntry);
  talk.syncQuestion(week.question);
  return true;
}

function showPicker() {
  for (const open of document.querySelectorAll('dialog[open]')) open.close();
  week = null;
  byId('book').hidden = true;
  byId('picker').hidden = false;
  drawLanguages('picker-list', (code) => choose(code, 'picker'));
  byId('picker-list').hidden = false;
}

function showBook() {
  byId('picker').hidden = true;
  byId('book').hidden = false;
}

function remember(code) {
  try {
    localStorage.setItem(REMEMBERED, code);
  } catch {
    // Private browsing may refuse; nothing depends on it.
  }
}

function recall() {
  try {
    return localStorage.getItem(REMEMBERED);
  } catch {
    return null;
  }
}

/** where: "picker" on the first visit, "settings" later. */
async function choose(code, where) {
  lockLanguages(`${where}-list`, true);
  byId(`${where}-error`).textContent = '';
  let words = null;
  try {
    words = await loadWords(code);
    await setLanguage(code);
    useWords(code, words);
    remember(code);
    talk.forgetAnswer();
    if (where === 'settings') closeSheet('settings-sheet');
    week ??= withoutList();
    draw();
    showBook();
    if (where === 'picker') byId('mic').focus();
    await refresh();
  } catch (error) {
    // Without the words of this language there is nothing to say yet, only a sign.
    byId(`${where}-error`).replaceChildren(words ? words[`err_${error.code}`] ?? words.err_unavailable : icon('alert'));
  } finally {
    lockLanguages(`${where}-list`, false);
  }
}

async function openBook(latest) {
  const code = latest?.language ?? recall();
  try {
    useWords(code, await loadWords(code));
  } catch {
    showPicker();
    return;
  }
  remember(code);
  week = latest ?? withoutList();
  setToday(week.today);
  draw();
  showBook();
  if (latest) talk.syncQuestion(latest.question);
  else {
    talk.showNote('err_offline', [{ key: 'retry', label: 'retry', picture: 'retry', onClick: () => window.location.reload() }]);
  }
}

async function start() {
  placeIcons();
  setMic('ready');
  connect();
  const latest = await getWeek().catch(() => null);
  if (latest ? latest.language : recall()) await openBook(latest);
  else showPicker();
}

function connect() {
  setUpSheets({ onSentence: talk.sendTyped });
  byId('mic').addEventListener('click', talk.tapMic);
  byId('hear').addEventListener('click', talk.hearWeek);
  byId('open-typed').addEventListener('click', () => openSheet('typed-sheet'));
  byId('open-add').addEventListener('click', openAdd);
  byId('open-settings').addEventListener('click', () => {
    byId('settings-error').textContent = '';
    drawLanguages('settings-list', (code) => (code === language() ? closeSheet('settings-sheet') : choose(code, 'settings')));
    openSheet('settings-sheet');
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) talk.leave();
    else if (week) refresh();
  });
  window.addEventListener('pageshow', (event) => { if (event.persisted && week) refresh(); });
  window.addEventListener('pagehide', talk.leave);
  window.addEventListener('online', () => { if (week) refresh(); });
  new ResizeObserver(([dock]) => {
    document.documentElement.style.setProperty('--dock', `${Math.ceil(dock.target.offsetHeight)}px`);
  }).observe(byId('dock'));
}

start();
