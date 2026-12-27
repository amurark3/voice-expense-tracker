import { getWeek, setLanguage } from './api.js';
import { connectBills } from './bill.js';
import { bookForms } from './bookforms.js';
import { createChat } from './chat.js';
import { copyLink, insideAnotherApp, openElsewhere } from './device.js';
import { drawer } from './drawer.js';
import { byId, measure, placeIcons } from './dom.js';
import { createHabits } from './habits.js';
import { createGoals } from './goals.js';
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
import { drawLanguages, lockLanguages } from './picker.js';
import { closeSheet, drawHelp, openHelp, openSheet, setUpSheets } from './sheets.js';
import { currentSlip, drawActions, drawSlip, refitSlip, setSlip, setToday } from './slip.js';
import { closeAction, copyAction, retryAction } from './slips.js';
import { connectStatements } from './statement.js';
import { createTalk } from './talk.js';
import { connectViews, openWeek, leaveViews, restoreView } from './views.js';
import { drawWaiting, drawWeek, focusEntry } from './week.js';
import { prepareWelcome } from './welcome.js';

const REMEMBERED = 'language'; // only so that a visit without internet can explain itself
let week = null;
let serverDay = null;
let asked = 0;
let choosing = false;
let warned = false;
let trouble = null; // the slip about a failed start, until a list arrives

const today = () => serverDay ?? indiaDay(Date.now()); // the phone's clock may be wrong
const withoutList = () => ({ today: today(), total: 0, categories: [], entries: [], customs: [], question: null, savings: null });

const talk = createTalk({ refresh, askPrice: (order) => (byId('chat').hidden || week?.goals?.goals.length) && buy.ask(order), openAdd, openEntry, onNoVisitor: showPicker, whereItWent: (changes) => month.whereItWent(changes) });
const chat = createChat({ talk, refresh, today, showPicker });
const month = createMonth({ drawMoney, openForm, openEntry, onNoVisitor: showPicker, today, serverDay: () => serverDay });
const { sheet, buy, savings } = bookForms({ today, week: () => week, refresh, saved: talk.savedByHand, showPicker });

const goals = createGoals({ refresh, saved: talk.savedByHand, limit: savings.open, buy: buy.open, showPicker });
const habits = createHabits({ refresh, saved: talk.savedByHand, goals, buy: buy.open, showPicker });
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
  byId('cover').hidden = byId('pages').hidden;
  goals.draw(week);
  habits.draw(week);
  savings.draw(week.goals?.month ?? week.savings, week.goals?.goals);
  buy.redraw(week);
  chat.refresh();
}
function draw() {
  drawMenu();
  drawBook();
  month.redraw();
  drawSlip();
  drawMic();
  sheet.redraw(week);
  drawHelp();
}
function keep(latest) {
  week = latest;
  learnNames(week.names);
  serverDay = week.today;
  setToday(serverDay);
  // What is left for today is another amount tomorrow.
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
  leaveViews();
  byId('book').hidden = true;
  byId('picker').hidden = false;
  byId('welcome').hidden = true;
  byId('choose-language').hidden = false;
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
    if (where === 'picker') byId('mic').focus();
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
  byId('cover').hidden = true;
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
    restoreView();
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
  connectViews();
  connectMenu(drawer(), { habits: habits.home, week: openWeek, goals: goals.open, month: month.open, savings: savings.open, chat: chat.open, language: openLanguages });
  const onImport = result => { talk.savedByHand(result); refresh(); };
  connectBills({ openAdd, onDone: onImport });
  connectStatements(async result => {
    const found = await refresh() && habits.found();
    // The rows were looked over a moment ago, and on a phone they would cover the habit.
    talk.savedByHand(found ? { ...result, changes: [], answer: result.tip ? `${t('money_saved')} ${result.answer}` : result.answer } : result);
    if (found) habits.arrive();
  });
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
