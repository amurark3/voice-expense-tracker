import { byId } from './dom.js';
import { markMenu } from './menu.js';

let HOME = 'week';
const views = new Map(); // name -> { isState, show }
const watchers = [];
let now = HOME;
let arriving = false;
let homeScroll = 0;

export const view = () => now;

/** isState(state): whether a step of the browser's history belongs to it. show(state): draws it, and calls turnTo(). */
export const addView = (name, { isState, show }) => views.set(name, { isState, show });

/** job(name) runs whenever another view has been opened, and once at the start. */
export const onView = (job) => { watchers.push(job); };

const nameOf = (state) => [...views].find(([, { isState }]) => isState(state))?.[0];

function arrange() {
  for (const part of ['cover', 'week-chart', 'weeks', 'pages']) byId(part).hidden = now !== 'week';
  markMenu(now === 'pot' ? 'goals' : now === 'habit' ? 'habits' : now);
  watchers.forEach((job) => job(now));
}

/** Shows a view without a new step to go back from. */
export function turnTo(name) {
  if (now === HOME && name !== HOME) homeScroll = window.scrollY;
  now = name;
  arrange();
}

/** The step for a view that is about to open, so that Back leads to the one before. A view that is open already keeps its step. */
export function takeStep(state) {
  const name = nameOf(state);
  const same = name && [now, nameOf(window.history.state)].includes(name);
  window.history[arriving || same ? 'replaceState' : 'pushState'](state, '');
}

/** The first page of a visit takes no step of its own: Back leaves the app. */
export function arrive(open) {
  arriving = true;
  try { open(); } finally { arriving = false; }
}

/** Opens the first page of the book. */
export function goHome() {
  if (now === HOME) return window.scrollTo(0, 0);
  takeStep({ view: HOME });
  comeHome();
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

/** After a reload, the view that was open opens again. Says whether there was one. */
export function restoreView() {
  const { state } = window.history;
  const name = nameOf(state);
  if (now === HOME && name) views.get(name).show(state);
  return Boolean(name);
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
  // The step of a page that was open before a reload stays as it is: some pages know theirs only after the book is there.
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
