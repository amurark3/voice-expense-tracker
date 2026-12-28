// The temporary history entry belongs to the drawer, never to the view underneath.
import { byId } from './dom.js';

function gestures(nav, buttons, close) {
  let start;
  nav.addEventListener('touchstart', ({ touches }) => { start = touches.length === 1 && touches[0]; });
  nav.addEventListener('touchend', ({ changedTouches: [end] }) => {
    if (start && start.clientX - end.clientX > Math.max(60, Math.abs(start.clientY - end.clientY))) close();
    start = null;
  });
  nav.addEventListener('keydown', (event) => {
    if (document.body.dataset.drawer !== 'true') return;
    if (event.key === 'Escape') return close();
    if (event.key !== 'Tab') return;
    const list = buttons();
    const [from, to] = event.shiftKey ? [list[0], list.at(-1)] : [list.at(-1), list[0]];
    if (document.activeElement === from) {
      event.preventDefault();
      to.focus();
    }
  });
}

export function drawer() {
  const wide = window.matchMedia('(width >= 900px)');
  const nav = byId('menu'), toggle = byId('menu-toggle'), shade = byId('menu-shade');
  const buttons = () => [...nav.querySelectorAll('button:not([hidden]):not(:disabled)')];
  let opened = false, pending = null;
  function paint(show) {
    opened = show;
    nav.inert = !show && !wide.matches;
    for (const id of ['views', 'dock', 'masthead']) byId(id).inert = show;
    shade.hidden = !show;
    document.body.dataset.drawer = String(show);
    toggle.setAttribute('aria-expanded', String(show));
    if (show) buttons()[0].focus();
  }
  function close(job = () => {}) {
    if (!opened) return job();
    pending = job;
    paint(false);
    toggle.focus({ preventScroll: true });
    history.back();
  }
  window.addEventListener('popstate', (event) => {
    if (!opened && !pending && !event.state?.drawer) return;
    event.stopImmediatePropagation();
    if (opened) { paint(false); toggle.focus({ preventScroll: true }); }
    else if (event.state?.drawer && !wide.matches) paint(true);
    const job = pending;
    pending = null;
    job?.();
  }, true);
  toggle.addEventListener('click', () => {
    if (pending || opened || wide.matches) return;
    history.pushState({ drawer: true }, '');
    paint(true);
  });
  for (const node of [shade, byId('menu-close')]) node.addEventListener('click', () => close());
  gestures(nav, buttons, () => { if (opened) close(); });
  wide.addEventListener('change', () => { if (opened) close(); else paint(false); });
  paint(false);
  return close;
}
