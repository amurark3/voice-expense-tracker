// The one sign that something is on its way: a thread that runs round a ring of stitches, in the place that was tapped.
import { icon } from './dom.js';
import { t } from './i18n.js';

const RING_AFTER = 50; // ms. What is there by then needs no sign
const SAID_AFTER = 400;
const waits = new Map(); // place -> what ends the wait there

/** A dialog hides the rest of the page from screen readers, so each has a line of its own. */
const newsNear = (place) => (place.closest('dialog') ?? document).querySelector('[data-news]');

/**
 * Shows the sign in a button until the function it returns is called. That may be done more than once.
 * locked: the button takes no more taps, which its own handler has to see to. words(): what screen readers hear, or null.
 */
export function waitAt(place, { locked = true, words = () => t('mic_working') } = {}) {
  waits.get(place)?.();
  const news = newsNear(place);
  let ring = null;
  let said = false;
  place.setAttribute('aria-busy', 'true');
  if (locked) place.setAttribute('aria-disabled', 'true');
  const timers = [
    setTimeout(() => { ring = icon('ring'); place.prepend(ring); }, RING_AFTER),
    setTimeout(() => { news.textContent = words() ?? ''; said = true; }, SAID_AFTER),
  ];
  function end() {
    if (waits.get(place) !== end) return;
    waits.delete(place);
    timers.forEach(clearTimeout);
    ring?.remove();
    if (said) news.textContent = '';
    place.removeAttribute('aria-busy');
    if (locked) place.removeAttribute('aria-disabled');
  }
  waits.set(place, end);
  return end;
}

/** Shows the sign in a button until the job is over, however it ends. Anything but a promise is over already. */
export function during(place, job) {
  if (typeof job?.then === 'function') {
    const end = waitAt(place);
    job.then(end, end);
  }
  return job;
}
