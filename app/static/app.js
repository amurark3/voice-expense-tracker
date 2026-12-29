import { connectAddresses, openAsked } from './address.js';
import { writeAmounts } from './amounts.js';
import { getWeek, setLanguage } from './api.js';
import { connectBills } from './bill.js';
import { bookForms } from './bookforms.js';
import { createChat } from './chat.js';
import { drawer } from './drawer.js';
import { byId, measure, placeIcons } from './dom.js';
import { createHabits } from './habits.js';
import { createGoals } from './goals.js';
import { createHome } from './home.js';
import { CATEGORIES, indiaDay } from './format.js';
import { language, loadWords, t, useWords } from './i18n.js';
import { LANGUAGES } from './languages.js';
import { recall, remember } from './memory.js';
import { drawLesson } from './lessons.js';
import { waitAt } from './loader.js';
import { connectMenu, drawMenu } from './menu.js';
import { drawMic, setMic } from './mic.js';
import { connectMoney, drawMoney } from './money.js';
import { createMonth } from './month.js';
import { learnNames, onNames } from './names.js';
import { onNewDay } from './newday.js';
import { connectPay } from './pay.js';
import { drawLanguages, lockLanguages } from './picker.js';
import { closeSheet, drawHelp, openSheet, setUpSheets } from './sheets.js';
import { createSign } from './sign.js';
import { currentSlip, drawSlip, refitSlip, setSlip, setToday } from './slip.js';
import { retryAction } from './slips.js';
import { connectStatements } from './statement.js';
import { createTalk } from './talk.js';
import { openWeek, leaveViews } from './views.js';
import { warnAboutApp } from './otherapp.js';
import { drawWaiting, drawWeek, focusEntry } from './week.js';
import { prepareWelcome } from './welcome.js';

const REMEMBERED = 'language'; // only so that a visit without internet can explain itself
let week = null;
let serverDay = null;
let asked = 0;
let choosing = false;
let trouble = null; // the slip about a failed start, until a list arrives

const today = () => serverDay ?? indiaDay(Date.now()); // the phone's clock may be wrong
const withoutList = () => ({ today: today(), total: 0, categories: [], entries: [], customs: [], question: null });

const talk = createTalk({ refresh, askPrice: (order) => byId('chat').hidden && buy.ask(order), openAdd, openEntry, onNoVisitor: showPicker, whereItWent: (changes) => month.whereItWent(changes) });
const chat = createChat({ talk, refresh, today, showPicker });
const month = createMonth({ drawMoney, openForm, openEntry, onNoVisitor: showPicker, today, serverDay: () => serverDay });
const { sheet, buy } = bookForms({ today, week: () => week, refresh, saved: talk.savedByHand, showPicker });
const goals = createGoals({ refresh, saved: talk.savedByHand, buy: buy.open, habit: (at) => habits.open(at), showPicker });
const habits = createHabits({ refresh, saved: talk.savedByHand, goals, buy: buy.open, month: month.openAt, showPicker });
const onImport = result => { talk.savedByHand(result); refresh(); };
const pay = connectPay();
const tap = (id) => () => byId(id).click();
const PLACES = { habits: habits.home, goals: goals.open, chat: chat.open, week: openWeek, month: month.open, pay: pay.open };
const home = createHome({ ...PLACES, speak: tap('mic'), example: habits.example, buy: buy.open, bill: tap('open-bill'), statement: tap('open-statement'), language: openLanguages });
PLACES.home = home.open;
const drawSign = createSign({ habits: () => habits.home(), goals: (goal) => (goal ? goals.jobs.select(goal) : goals.open()) });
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
  const inMonth = month.isOpen() || byId('month').contains(document.activeElement);
  byId('entry-sheet').addEventListener('close', () => (inMonth ? month : { focusEntry }).focusEntry(entry.id), { once: true });
  // The slip may hold an older version than the list.
  sheet.open(known.entries.find((one) => one.id === entry.id) ?? entry, known);
}
function switchLanguage(code, words) {
  useWords(code, words);
  remember(REMEMBERED, code);
  talk.forgetAnswer();
}
function drawBook() {
  drawWeek(week, openEntry);
  byId('week-chart').hidden = byId('cover').hidden = byId('pages').hidden;
  goals.draw(week);
  habits.draw(week);
  drawSign(week);
  buy.redraw(week);
  chat.refresh();
}
function draw() {
  drawMenu();
  drawBook();
  month.redraw();
  pay.redraw();
  home.redraw();
  drawSlip();
  drawMic();
  sheet.redraw(week);
  drawHelp();
}
function keep(latest) {
  week = latest;
  learnNames(week.names);
  serverDay = week.today;
  setToday(serverDay, week.entries);
  onNewDay(serverDay, returned);
}

/** Reloads the list. Only the newest reply counts, and the old list stays when there is none. */
async function refresh(turn) {
  const before = week?.goals;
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
  if (latest.language !== language()) {
    const words = await loadWords(latest.language).catch(() => null);
    if (mine !== asked || !words) return false;
    switchLanguage(latest.language, words);
    take(latest);
    return true;
  }
  keep(latest);
  drawBook();
  if (turn?.kind) goals.voice(turn, before);
  if (trouble && currentSlip() === trouble) setSlip(null);
  talk.syncQuestion(week.question);
  return true;
}
function showPicker() {
  for (const open of document.querySelectorAll('dialog[open]')) open.close();
  week = null;
  goals.draw(withoutList());
  habits.draw(withoutList());
  month.leave();
  byId('book').hidden = true;
  leaveViews();
  byId('picker').hidden = false;
  byId('welcome').hidden = true;
  byId('choose-language').hidden = false;
}
function showBook() {
  byId('picker').hidden = true;
  byId('book').hidden = false;
  warnAboutApp();
}

/** where: "picker" on the first visit, "settings" later. tapped: the button that shows progress. */
async function choose(code, where, tapped) {
  if (choosing) return;
  let words = null;
  // In settings the page speaks its own language until the new one is there. On the first visit it has none yet.
  const complain = (failure) => {
    const [text, note] = where === 'settings' ? [t(failure ?? 'err_language'), failure ?? 'err_language']
      : [words?.[failure ?? 'err_start'] ?? LANGUAGES.find((one) => one.code === code).trouble];
    byId(`${where}-error`).textContent = text;
    // The sheet was closed before the answer came.
    if (note && !byId('settings-sheet').open) talk.showNote(note);
  };
  choosing = true;
  lockLanguages(`${where}-list`, true);
  // On the first visit there are no words yet. The menu shows it too, for when the sheet is closed meanwhile.
  const ends = [waitAt(tapped, { words: () => words?.mic_working ?? (language() && t('mic_working')) }),
    waitAt(byId('menu-language'), { words: () => null })];
  byId(`${where}-error`).textContent = '';
  try {
    words = await loadWords(code);
    await setLanguage(code);
    const latest = await getWeek();
    if (!latest.language) {
      complain('err_cookies');
      return;
    }
    switchLanguage(code, words);
    if (where === 'settings') closeSheet('settings-sheet');
    take(latest);
    if (where === 'picker') openAsked(PLACES);
  } catch (error) {
    complain(error.code && error.code !== 'unavailable' ? `err_${error.code}` : null);
  } finally {
    choosing = false;
    ends.forEach((end) => end());
    lockLanguages(`${where}-list`, false);
  }
}

/** Shows a list that was just loaded. */
function take(latest) {
  asked += 1;
  keep(latest);
  draw();
  showBook();
  month.refresh();
  talk.syncQuestion(week.question);
}

async function openBook(code) {
  useWords(code, await loadWords(code));
  remember(REMEMBERED, code);
  setToday(today());
  drawMenu();
  drawWaiting();
  byId('week-chart').hidden = byId('cover').hidden = true;
  drawMic();
  showBook();
}
function startFailed(code) {
  week = withoutList();
  draw();
  for (const part of ['cover', 'week-chart', 'pages']) byId(part).hidden = true; // not ₹0 to someone whose book did not arrive
  trouble = { note: code === 'offline' ? 'err_offline' : 'err_start', actions: () => [retryAction(() => window.location.reload())] };
  setSlip(trouble);
}

/** Open a remembered book right away. A late empty week must leave the welcome or picker as it is. */
async function start() {
  placeIcons();
  setMic('ready');
  connect();
  const before = recall(REMEMBERED);
  prepareWelcome((code, button) => choose(code, 'picker', button));
  if (!before) byId('welcome').hidden = false;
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
  } else if (!latest.language) {
    if (before) showPicker();
  } else {
    if (latest.language !== language()) await openBook(latest.language).catch(showPicker);
    if (language()) take(latest);
    openAsked(PLACES);
  }
}

/** Back on the page or back online: the list may be old, and something may still wait to be sent. */
function returned() {
  if (!week) return;
  refresh();
  if (navigator.onLine) talk.backOnline();
}
function openLanguages() {
  if (choosing) return;
  byId('settings-error').textContent = '';
  drawLanguages('settings-list', (code, tapped) => (code === language() ? closeSheet('settings-sheet') : choose(code, 'settings', tapped)));
  openSheet('settings-sheet');
}
function connect() {
  byId('get-started').addEventListener('click', () => {
    showPicker();
    byId('picker-title').focus();
  });
  onNames(() => { drawLesson(); refitSlip(); });
  setUpSheets({ onSentence: talk.sendTyped });
  byId('mic').addEventListener('click', talk.tapMic);
  byId('drop').addEventListener('click', () => {
    talk.drop();
    byId('mic').focus({ preventScroll: true }); // the button itself is gone
  });
  byId('hear').addEventListener('click', talk.hearWeek);
  byId('open-typed').addEventListener('click', () => openSheet('typed-sheet'));
  byId('open-add').addEventListener('click', openAdd);
  connectAddresses();
  byId('masthead-home').addEventListener('click', home.open);
  writeAmounts();
  connectMenu(drawer(), { ...PLACES, language: openLanguages });
  connectBills({ openAdd, onDone: onImport });
  connectStatements(habits.imported);
  connectMoney(onImport, today);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) talk.leave();
    else returned();
  });
  window.addEventListener('pageshow', (event) => { if (event.persisted) returned(); });
  window.addEventListener('pagehide', talk.leave);
  window.addEventListener('online', returned);
  measure('dock');
  measure('masthead');
}

start();
