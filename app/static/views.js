import { byId } from './dom.js';
import { markMenu } from './menu.js';

let HOME = 'week';
const views = new Map(); // name -> { isState, show }
const watchers = [];
let now = HOME;
let leaving = false; // on the way back, which takes a moment
let homeScroll = 0;

export const view = () => now;

/** isState(state): whether a step of the browser's history belongs to it. show(state): draws it, and calls turnTo(). */
export const addView = (name, { isState, show }) => views.set(name, { isState, show });

/** job(name) runs whenever another view has been opened, and once at the start. */
export const onView = (job) => { watchers.push(job); };

const nameOf = (state) => [...views].find(([, { isState }]) => isState(state))?.[0];

function arrange() {
  for (const part of ['cover', 'weeks', 'pages']) byId(part).hidden = now !== 'week';
  markMenu(now === 'pot' ? 'goals' : now === 'habit' ? 'habits' : now);
  watchers.forEach((job) => job(now));
}

/** Shows a view without a new step to go back from. */
export function turnTo(name) {
  if (now === HOME && name !== HOME) homeScroll = window.scrollY;
  leaving = false;
  now = name;
  arrange();
}

/** The step for a view that is about to open. After a reload the old one is still there, and a second would need a second Back. */
export function takeStep(state) {
  const isBeside = now !== HOME || nameOf(window.history.state);
  window.history[isBeside ? 'replaceState' : 'pushState'](state, '');
}

/** The same way as the phone's Back button, so that the step is used up. */
export function goHome() {
  if (now === HOME) window.scrollTo(0, 0);
  else if (!leaving) {
    leaving = true;
    window.history.back();
  }
}

function comeHome() {
  const hadFocus = byId('views').contains(document.activeElement);
  turnTo(HOME);
  window.scrollTo(0, homeScroll);
  if (hadFocus) (byId('menu')?.inert ? byId('menu-toggle') : byId('menu-' + HOME)).focus({ preventScroll: true });
}

/** Without the Back button, when the list itself is gone. */
export function leaveViews() {
  if (now !== HOME) window.history.replaceState(null, '');
  turnTo(HOME);
}

/** After a reload, the view that was open opens again. */
export function restoreView() {
  const { state } = window.history;
  if (now === HOME && nameOf(state)) views.get(nameOf(state)).show(state);
}

export function connectViews() {
  window.addEventListener('popstate', ({ state }) => {
    if (nameOf(state)) views.get(nameOf(state)).show(state);
    else if (now !== HOME) comeHome();
  });
  arrange();
}

// Older books can still open while the new endpoints roll out.
export function landing(named, habits) {
  const next = habits ? 'habits' : named ? 'goals' : 'week';
  if (next === HOME) return;
  HOME = next;
  homeScroll = 0;
  // A page that was open before a reload keeps its step, and restoreView() opens it.
  if (!nameOf(window.history.state)) window.history.replaceState(null, '');
  turnTo(HOME);
  window.scrollTo(0, 0);
}

export function openWeek() {
  if (HOME === 'week') return goHome();
  takeStep({ view: 'week' });
  turnTo('week');
  window.scrollTo(0, 0);
}
addView('week', { isState: state => state?.view === 'week', show: () => turnTo('week') });
