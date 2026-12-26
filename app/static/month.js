// The month view: what is open, what is chosen in it, and how the phone's Back button closes it.
import { getMonth, getWeek } from './api.js';
import { byId } from './dom.js';
import { dayName } from './format.js';
import { fill } from './i18n.js';
import { createMonthPage } from './monthpage.js';
import { learnNames } from './names.js';
import { beyondList, shiftMonth } from './sums.js';

const NOTHING = { day: null, category: null, all: false };
const monthOf = (day) => day.slice(0, 7);
const isMonth = (value) => /^\d{4}-\d{2}$/.test(value ?? '');

/** openForm(day) adds an expense; openEntry(entry) edits one; today() is the day in India;
 * serverDay() is the same, but null until the server has said it. */
export function createMonth({ openForm, openEntry, onNoVisitor, today, serverDay }) {
  let open = false;
  let found = null; // what is drawn
  let wanted = null; // { month, day } asked for last, until it is there
  let chosen = NOTHING;
  let asked = 0;
  let weekScroll = 0;

  const page = createMonthPage({
    choose, add: openForm, openEntry, retry: () => load(wanted.month, wanted.day),
    showAll: (all) => { chosen = { ...chosen, all }; page.draw(found, chosen); },
  });

  /** A day or a category, never both. */
  function choose({ day = null, category = null }) {
    chosen = { ...chosen, day, category };
    page.draw(found, chosen);
    if (category) showList();
  }

  function showList() {
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    byId('month-list').scrollIntoView({ block: 'start', behavior: calm ? 'auto' : 'smooth' });
  }

  const thisMonth = () => serverDay() && monthOf(serverDay());

  /**
   * Only the newest reply counts. The month on the page stays until the next one is there.
   * month: null for the current one, while only the server knows which that is.
   */
  async function load(month, day = null) {
    asked += 1;
    const mine = asked;
    wanted = { month, day };
    page.setBusy(true);
    page.setNote(found ? null : 'mic_working');
    let latest = null;
    let code = null;
    try {
      latest = await getMonth(month ?? monthOf((await getWeek()).today));
    } catch (error) {
      code = error.code;
    }
    if (mine !== asked || !open) return;
    page.setBusy(false);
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
    page.draw(found, chosen);
  }

  function failed(code) {
    if (code === 'no_visitor') onNoVisitor();
    else page.setNote(code === 'offline' ? 'err_offline' : 'err_start', true);
  }

  function setOpen(now) {
    open = now;
    byId('month').hidden = !now;
    byId('cover').hidden = now;
    byId('pages').hidden = now;
  }

  function show(month, day = null) {
    if (!open) {
      weekScroll = window.scrollY;
      found = null;
      chosen = NOTHING;
      setOpen(true);
      page.drawWaiting(month);
      window.scrollTo(0, 0);
      byId('month-name').focus({ preventScroll: true });
    } else if (day) window.scrollTo(0, 0);
    load(month, day);
  }

  function openMonth(month = thisMonth(), day = null) {
    // After a reload the step of the open month is still there, and a second one would need a second Back.
    if (!open) window.history[isMonth(window.history.state?.month) ? 'replaceState' : 'pushState']({ month }, '');
    show(month, day);
  }

  function hide() {
    asked += 1;
    setOpen(false);
    window.scrollTo(0, weekScroll);
    byId('open-month').focus({ preventScroll: true });
  }

  /** Without the Back button, when the list itself is gone. */
  function leave() {
    if (!open) return;
    asked += 1;
    setOpen(false);
    window.history.replaceState(null, '');
  }

  /** After a reload, the month that was open opens again. */
  function restore() {
    if (!open && isMonth(window.history.state?.month)) show(window.history.state.month);
  }

  /** For the slip: where a change went, when nothing on the screen shows it. */
  function whereItWent(changes) {
    const dates = changes.filter((change) => change.after).map((change) => change.after.date);
    const day = open ? dates.find((date) => monthOf(date) !== found?.month) : beyondList(dates, today());
    if (!day) return null;
    return { note: fill('saved_under', { day: dayName(day, today()) }), open: () => openMonth(monthOf(day), day) };
  }

  /** Quick taps count from the month asked for, not from the one still shown. */
  function step(by) {
    const month = shiftMonth(wanted.month, by);
    if (found && month >= found.first && month <= found.last) load(month);
  }

  window.addEventListener('popstate', (event) => {
    if (isMonth(event.state?.month)) show(event.state.month);
    else if (open) hide();
  });
  byId('month-back').addEventListener('click', () => window.history.back());
  byId('month-before').addEventListener('click', () => step(-1));
  byId('month-after').addEventListener('click', () => step(1));

  return {
    open: () => openMonth(), leave, restore, whereItWent, focusEntry: page.focusEntry,
    isOpen: () => open, day: () => (open ? chosen.day : null),
    refresh: () => { if (open) load(wanted.month, wanted.day); },
    redraw: () => { if (open && found) page.draw(found, chosen); },
  };
}
