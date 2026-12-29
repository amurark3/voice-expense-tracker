// The month view: which month is there and what is chosen in it.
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
  let found = null; // what is drawn
  let wanted = null; // { month, day } asked for last, until it is there
  let chosen = NOTHING;
  let asked = 0;
  let endWait = null;

  const page = createMonthPage({
    drawMoney, isRoomy: () => wide.matches, choose, openMonth: (month) => load(month, null), add: openForm, openEntry, retry: () => load(wanted.month, wanted.day, { again: true }),
    showAll: (all) => { chosen = { ...chosen, all }; page.draw(found, chosen); },
  });
  const isOpen = () => view() === 'month';

  /** A day or a category, never both. */
  function choose({ day = null, category = null }) {
    chosen = { ...chosen, day, category };
    page.draw(found, chosen);
    if (category) bring('month-list', 'start');
  }

  /** The entries of a category stand below the charts, out of sight at times. What a day came to is told below the calendar. */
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
   */
  async function load(month, day = null, { tapped = null, again = false } = {}) {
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
    if (!isOpen()) return;
    if (latest) take(latest, day);
    else failed(code);
  }

  function take(latest, day) {
    learnNames(latest.names);
    const isSame = latest.month === found?.month;
    const kept = isSame ? chosen : NOTHING;
    const stillThere = latest.categories.some((one) => one.category === kept.category);
    chosen = { ...kept, category: stillThere ? kept.category : null, ...(day ? { day, category: null } : {}) };
    found = latest;
    wanted = { month: latest.month, day: null };
    if (!isSame) window.history.replaceState({ month: latest.month }, '');
    page.setNote(null);
    page.draw(found, chosen, true);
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
      forget();
      page.drawWaiting(month);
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
  }

  /** The list is there, or may have changed. */
  function refresh() {
    if (isOpen()) load(wanted?.month ?? thisMonth(), wanted?.day);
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
    byId('month').hidden = name !== 'month';
    if (name !== 'month') drop();
  });
  wide.addEventListener('change', refresh);
  byId('month-before').addEventListener('click', () => step(-1, byId('month-before')));
  byId('month-after').addEventListener('click', () => step(1, byId('month-after')));

  return {
    open: () => openMonth(), openAt: (day) => openMonth(monthOf(day), day), leave, refresh, whereItWent, focusEntry: page.focusEntry,
    isOpen, day: () => (isOpen() ? chosen.day : null),
    redraw: () => { if (isOpen() && found) page.draw(found, chosen, false); },
  };
}
