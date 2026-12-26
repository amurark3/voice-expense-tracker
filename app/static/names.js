// Names in the language of the page. An entry keeps the words that were said; only what is shown here changes.
import { translateNames } from './api.js';
import { language } from './i18n.js';

const AT_ONCE = 40; // as many as the server takes
const REST = 60 * 1000; // after a failure
const HUSH = 300; // ms in which a screen reader would still notice a change
const known = new Map(); // language -> Map of the name as it was said -> as it is shown
const asked = new Map(); // language -> Set of names, so that each is asked about only once
let asking = false;
let restsUntil = 0;
let listener = () => {};

const of = (all, code, empty) => all.get(code) ?? all.set(code, empty()).get(code);
const knownNow = () => of(known, language(), () => new Map());
const askedNow = () => of(asked, language(), () => new Set());

export const shownName = (name) => knownNow().get(name) ?? name;

/** job() runs after names on the page have changed. */
export function onNames(job) {
  listener = job;
}

/** What the server knows already. Taken in before drawing, so that nothing has to change afterwards. */
export function learnNames({ language: code, shown } = {}) {
  if (!code) return;
  const names = of(known, code, () => new Map());
  for (const [name, text] of Object.entries(shown)) names.set(name, text);
}

const marked = () => [...document.querySelectorAll('[data-name]')];

function missing() {
  const names = new Set(marked().map((node) => node.dataset.name));
  return [...names].filter((name) => /\p{L}/u.test(name) && !knownNow().has(name) && !askedNow().has(name)).slice(0, AT_ONCE);
}

/** The slip is read out when it is drawn. A name that changes in it must not start that again. */
function hushed(regions) {
  for (const region of regions) {
    const before = region.getAttribute('aria-live');
    if (before === 'off') continue;
    region.setAttribute('aria-live', 'off');
    setTimeout(() => region.setAttribute('aria-live', before), HUSH);
  }
}

/** Only the words change. What has the focus, what is open and what was typed stay as they are. */
function changeInPlace() {
  const changed = marked().filter((node) => node.textContent !== shownName(node.dataset.name));
  if (!changed.length) return;
  hushed(new Set(changed.map((node) => node.closest('[aria-live]')).filter(Boolean)));
  for (const node of changed) node.textContent = shownName(node.dataset.name);
  listener();
}

/** Asks for the names on the page that are not known yet. Called after anything was drawn. */
export async function askForNames() {
  if (asking || !language() || performance.now() < restsUntil) return;
  const names = missing();
  if (!names.length) return;
  const mine = askedNow();
  asking = true;
  for (const name of names) mine.add(name);
  try {
    learnNames(await translateNames(names));
    changeInPlace();
  } catch {
    // The names stay as they were said, which is always right.
    for (const name of names) mine.delete(name);
    restsUntil = performance.now() + REST;
  } finally {
    asking = false;
  }
  // The rest of a long list, or what was drawn meanwhile.
  askForNames();
}
