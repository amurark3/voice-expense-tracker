// The month view: which month is there and what is chosen in it.
// On a wide screen the month also lies open beside the week, without a step to go back from.
import { getMonth, getWeek } from './api.js';
import { byId } from './dom.js';
import { dayName } from './format.js';
import { fill } from './i18n.js';
import { waitAt } from './loader.js';
import { createMonthPage } from './monthpage.js';
import { learnNames } from './names.js';
import { beyondList, shiftMonth } from './sums.js';
import { addView, onView, takeStep, turnTo, view } from './views.js';

const NOTHING = { day: null, category: null, all: false };
const monthOf = (day) => day.slice(0, 7);
const isMonth = (value) => /^\d{4}-\d{2}$/.test(value ?? '');

/** openForm(day) adds an expense; openEntry(entry) edits one; today() is the day in India;
 * serverDay() is the same, but null until the server has said it. */
export function createMonth({ drawMoney, openForm, openEntry, onNoVisitor, today, serverDay }) {
  const wide = window.matchMedia('(min-width: 760px) and (min-height: 480px)'); // the same width as in desk.css
  let hasBook = false; // whether there is a list to show a month of
  let found = null; // what is drawn
  let wanted = null; // { month, day } asked for last, until it is there
  let chosen = NOTHING;
  let asked = 0;
  let endWait = null;

  const page = createMonthPage({
    drawMoney, isRoomy: () => wide.matches, choose, openMonth: (month) => load(month, null, { isTold: true }), add: openForm, openEntry, retry: () => load(wanted.month, wanted.day, { again: true }),
    showAll: (all) => { chosen = { ...chosen, all }; page.draw(found, chosen); },
  });
  const isOpen = () => view() === 'month';
  const isShown = () => isOpen() || (hasBook && wide.matches && view() === 'week');

  /** A day or a category, never both. */
  function choose({ day = null, category = null }) {
    chosen = { ...chosen, day, category };
    page.draw(found, chosen);
    if (category) bring('month-list', 'start');
    else if (day) bring('month-day', 'nearest');
  }

  /** What was chosen opens below the charts, out of sight at times. */
  function bring(id, block) {
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    byId(id).scrollIntoView({ block, behavior: calm ? 'auto' : 'smooth' });
  }

  const thisMonth = () => serverDay() && monthOf(serverDay());

  function waitOver() {
    endWait?.();
    endWait = null;
  }

  /**
   * Only the newest reply counts. The month on the page stays until the next one is there.
   * month: null for the current one, while only the server knows which that is. tapped: the button that asked for it.
   * isTold: whether screen readers hear of the new month beside the week as well.
   */
  async function load(month, day = null, { tapped = null, again = false, isTold = Boolean(tapped) } = {}) {
    asked += 1;
    const mine = asked;
    const isNoted = !found || again;
    wanted = { month, day };
    if (tapped) {
      waitOver();
      // The note is read out already.
      endWait = waitAt(tapped, { locked: false, ...(isNoted ? { words: () => null } : {}) });
    }
    page.setTurning(Boolean(found) && month !== found.month);
    page.setNote(isNoted ? 'mic_working' : null);
    let latest = null;
    let code = null;
    try {
      latest = await getMonth(month ?? monthOf((await getWeek()).today));
    } catch (error) {
      code = error.code;
    }
    if (mine !== asked) return;
    waitOver();
    page.setTurning(false);
    if (!isShown()) return;
    if (latest) take(latest, day, isOpen() || isTold);
    else failed(code);
  }

  function take(latest, day, isTold) {
    learnNames(latest.names);
    const isSame = latest.month === found?.month;
    const kept = isSame ? chosen : NOTHING;
    const stillThere = latest.categories.some((one) => one.category === kept.category);
    chosen = { ...kept, category: stillThere ? kept.category : null, ...(day ? { day, category: null } : {}) };
    found = latest;
    wanted = { month: latest.month, day: null };
    if (isOpen() && !isSame) window.history.replaceState({ month: latest.month }, '');
    page.setNote(null);
    page.draw(found, chosen, isTold);
  }

  function failed(code) {
    if (code === 'no_visitor') onNoVisitor();
    else page.setNote(code === 'offline' ? 'err_offline' : 'err_start', true);
  }

  function forget() {
    found = null;
    chosen = NOTHING;
  }

  function show(month, day = null, tapped = null) {
    if (!isOpen()) {
      if (!isShown() || !found || month !== found.month) {
        forget();
        page.drawWaiting(month);
      }
      turnTo('month');
      window.scrollTo(0, 0);
      byId('month-name').focus({ preventScroll: true });
    } else if (day || month === found?.month) window.scrollTo(0, 0);
    load(month, day, { tapped });
  }

  function openMonth(month = thisMonth(), day = null) {
    takeStep({ month });
    show(month, day, byId('menu-month'));
  }

  /** What is still on its way is not wanted any more. */
  function drop() {
    asked += 1;
    waitOver();
  }

  /** When the list itself is gone. */
  function leave() {
    drop();
    forget();
    hasBook = false;
  }

  /** The list is there, or may have changed. */
  function refresh() {
    hasBook = true;
    byId('month').hidden = !isShown();
    if (isShown()) load(wanted?.month ?? thisMonth(), wanted?.day);
  }

  /** For the slip: where a change went, when nothing on the screen shows it. */
  function whereItWent(changes) {
    const dates = changes.filter((change) => change.after).map((change) => change.after.date);
    const day = isOpen() ? dates.find((date) => monthOf(date) !== found?.month) : beyondList(dates, today());
    if (!day) return null;
    return { note: fill('saved_under', { day: dayName(day, today()) }), open: () => openMonth(monthOf(day), day) };
  }

  /** Quick taps count from the month asked for, not from the one still shown. */
  function step(by, tapped) {
    const month = shiftMonth(wanted.month, by);
    if (found && month >= found.first && month <= found.last) load(month, null, { tapped });
  }

  addView('month', { isState: (state) => isMonth(state?.month), show: ({ month }) => show(month) });
  onView((name) => {
    byId('month').hidden = !isShown();
    if (!isShown()) drop();
    // Beside the week again, it may have missed something.
    else if (name === 'week' && hasBook) refresh();
  });
  wide.addEventListener('change', () => { if (hasBook) refresh(); });
  byId('month-before').addEventListener('click', () => step(-1, byId('month-before')));
  byId('month-after').addEventListener('click', () => step(1, byId('month-after')));

  return {
    open: () => openMonth(), openAt: (day) => openMonth(monthOf(day), day), leave, refresh, whereItWent, focusEntry: page.focusEntry,
    isOpen, day: () => (isShown() ? chosen.day : null),
    redraw: () => { if (isShown() && found) page.draw(found, chosen, false); },
  };
}
