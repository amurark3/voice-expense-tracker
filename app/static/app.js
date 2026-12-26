// Starts the page and connects its parts.
import { getWeek, setLanguage } from './api.js';
import { copyLink, insideAnotherApp, openElsewhere } from './device.js';
import { byId, placeIcons } from './dom.js';
import { createEntrySheet } from './entry.js';
import { CATEGORIES, indiaDay } from './format.js';
import { language, loadWords, t, useWords } from './i18n.js';
import { LANGUAGES } from './languages.js';
import { recall, remember } from './memory.js';
import { drawLesson } from './lessons.js';
import { drawMic, setMic } from './mic.js';
import { createMonth } from './month.js';
import { learnNames, onNames } from './names.js';
import { drawLanguages, lockLanguages } from './picker.js';
import { closeSheet, openHelp, openSheet, setUpSheets } from './sheets.js';
import { currentSlip, drawActions, drawSlip, refitSlip, setSlip, setToday } from './slip.js';
import { closeAction, copyAction, retryAction } from './slips.js';
import { createTalk } from './talk.js';
import { drawWaiting, drawWeek, focusEntry } from './week.js';

const REMEMBERED = 'language'; // only so that a visit without internet can explain itself
let week = null;
let serverDay = null;
let asked = 0;
let choosing = false;
let warned = false;
let trouble = null; // the slip about a failed start, until a list arrives

const today = () => serverDay ?? indiaDay(Date.now()); // the phone's clock may be wrong
const withoutList = () => ({ today: today(), total: 0, categories: [], entries: [], customs: [], question: null });

const talk = createTalk({ refresh, openAdd, openEntry, onNoVisitor: showPicker, whereItWent: (changes) => month.whereItWent(changes) });
const month = createMonth({ openForm, openEntry, onNoVisitor: showPicker, today, serverDay: () => serverDay });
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

function openForm(day) {
  sheet.open(null, week ?? withoutList(), day);
}

/** The day chosen in the month is filled in. */
function openAdd() {
  openForm(month.day() ?? undefined);
}

function openEntry(entry) {
  // The month can be there before the list. The form still needs the entry's own category to choose from.
  const known = week ?? { ...withoutList(), customs: CATEGORIES.includes(entry.category) ? [] : [entry.category] };
  // The slip may hold an older version than the list.
  sheet.open(known.entries.find((one) => one.id === entry.id) ?? entry, known);
  byId('entry-sheet').addEventListener('close', () => (month.isOpen() ? month : { focusEntry }).focusEntry(entry.id), { once: true });
}

function draw() {
  drawWeek(week, openEntry);
  month.redraw();
  drawSlip();
  drawMic();
}

function keep(latest) {
  week = latest;
  learnNames(week.names);
  serverDay = week.today;
  setToday(serverDay);
}

/** Reloads the list. Only the newest reply counts, and the old list stays when there is none. */
async function refresh() {
  month.refresh();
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
  keep(latest);
  drawWeek(week, openEntry);
  if (trouble && currentSlip() === trouble) setSlip(null);
  talk.syncQuestion(week.question);
  return true;
}

function showPicker() {
  for (const open of document.querySelectorAll('dialog[open]')) open.close();
  week = null;
  month.leave();
  byId('book').hidden = true;
  byId('picker').hidden = false;
  drawLanguages('picker-list', (code) => choose(code, 'picker'));
  byId('picker-list').hidden = false;
}

function showBook() {
  byId('picker').hidden = true;
  byId('book').hidden = false;
  if (!warned && insideAnotherApp() && !currentSlip()) warnAboutApp();
}

/** Said before anything is saved, because the list stays in the browser it was made in. */
function warnAboutApp() {
  warned = true;
  let copied = false;
  const copy = async () => {
    copied = await copyLink();
    if (copied) drawActions();
    else openHelp();
  };
  setSlip({ text: openElsewhere(), actions: () => [copyAction(copy, copied), closeAction(() => setSlip(null))] });
}

/** where: "picker" on the first visit, "settings" later. */
async function choose(code, where) {
  const complain = (text) => { byId(`${where}-error`).textContent = text; };
  choosing = true;
  lockLanguages(`${where}-list`, true);
  complain('');
  let words = null;
  try {
    words = await loadWords(code);
    await setLanguage(code);
    const latest = await getWeek();
    if (!latest.language) {
      complain(words.err_cookies);
      return;
    }
    useWords(code, words);
    remember(REMEMBERED, code);
    talk.forgetAnswer();
    if (where === 'settings') closeSheet('settings-sheet');
    take(latest);
    if (where === 'picker') byId('mic').focus();
  } catch (error) {
    complain(words?.[`err_${error.code}`] ?? LANGUAGES.find((one) => one.code === code).trouble);
  } finally {
    choosing = false;
    lockLanguages(`${where}-list`, false);
  }
}

/** Shows a list that was just loaded. */
function take(latest) {
  asked += 1;
  keep(latest);
  draw();
  showBook();
  talk.syncQuestion(week.question);
}

async function openBook(code) {
  useWords(code, await loadWords(code));
  remember(REMEMBERED, code);
  setToday(today());
  drawWaiting();
  drawMic();
  showBook();
}

function startFailed(code) {
  week = withoutList();
  draw();
  const reload = retryAction(() => window.location.reload());
  trouble = { note: code === 'offline' ? 'err_offline' : 'err_start', actions: () => [reload] };
  setSlip(trouble);
}

/** Someone who was here before sees the book at once, everyone else the languages. The server has the last word. */
async function start() {
  placeIcons();
  setMic('ready');
  connect();
  const before = recall(REMEMBERED);
  if (!before) showPicker();
  const opened = before && openBook(before).catch(showPicker);
  let latest = null;
  let code = null;
  try {
    latest = await getWeek();
  } catch (error) {
    code = error.code;
  }
  await opened;
  if (choosing || week) return;
  if (!latest) {
    if (language()) startFailed(code);
  } else if (!latest.language) showPicker();
  else {
    if (latest.language !== language()) await openBook(latest.language).catch(showPicker);
    if (language()) take(latest);
    month.restore();
  }
}

/** Back on the page or back online: the list may be old, and something may still wait to be sent. */
function returned() {
  if (!week) return;
  refresh();
  if (navigator.onLine) talk.backOnline();
}

function connect() {
  onNames(() => { drawLesson(); refitSlip(); });
  setUpSheets({ onSentence: talk.sendTyped });
  byId('mic').addEventListener('click', talk.tapMic);
  byId('drop').addEventListener('click', talk.drop);
  byId('hear').addEventListener('click', talk.hearWeek);
  byId('open-typed').addEventListener('click', () => openSheet('typed-sheet'));
  byId('open-add').addEventListener('click', openAdd);
  byId('open-month').addEventListener('click', month.open);
  byId('open-settings').addEventListener('click', () => {
    byId('settings-error').textContent = '';
    drawLanguages('settings-list', (code) => (code === language() ? closeSheet('settings-sheet') : choose(code, 'settings')));
    openSheet('settings-sheet');
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) talk.leave();
    else returned();
  });
  window.addEventListener('pageshow', (event) => { if (event.persisted) returned(); });
  window.addEventListener('pagehide', talk.leave);
  window.addEventListener('online', returned);
  new ResizeObserver(([dock]) => {
    document.documentElement.style.setProperty('--dock', `${Math.ceil(dock.target.offsetHeight)}px`);
  }).observe(byId('dock'));
}

start();
