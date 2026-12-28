// Every page of the book has its own address, so that it can be linked to, bookmarked and refreshed.
import { byId } from './dom.js';
import { arrive, connectViews, onView, restoreView } from './views.js';

// The server answers all of these with the same page: PAGES in main.py.
const PATHS = { home: '/', habits: '/habits', habit: '/habits', goals: '/goals', pot: '/goals', chat: '/talk', week: '/week', month: '/month', pay: '/coming-soon' };
const asked = window.location.pathname; // before the first page is drawn

/** The address follows the page that is open. While a language is being chosen there is no page yet. */
export function connectAddresses() {
  onView((name) => {
    if (byId('book').hidden || PATHS[name] === window.location.pathname) return;
    window.history.replaceState(window.history.state, '', PATHS[name]);
  });
  connectViews();
}

/** Opens what was open before a reload, or else the page the address names. open: how to open each page, by name. */
export function openAsked(open) {
  const name = Object.keys(PATHS).find((one) => PATHS[one] === asked);
  if (restoreView()) return;
  window.history.replaceState(null, ''); // an open menu is not opened again
  arrive(open[name] ?? open.home);
}
