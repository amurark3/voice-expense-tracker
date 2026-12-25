// One quiet example at a time of what can be said, until the user has done it once.
import { byId } from './dom.js';
import { t } from './i18n.js';
import { recall, remember } from './memory.js';

const LESSONS = { change: 'try_change', ask: 'try_ask' };
const learned = new Set(Object.keys(LESSONS).filter((name) => recall(`learned_${name}`)));
let started = false;

export function drawLesson() {
  const next = started && Object.keys(LESSONS).find((name) => !learned.has(name));
  byId('hint').textContent = next ? `${t('first_title')}: “${t(LESSONS[next])}”` : '';
}

/** There is something to correct or ask about only after the first save. */
export function startLessons(hasEntries) {
  started = hasEntries;
  drawLesson();
}

/** What a spoken or typed sentence did shows what the user knows already. */
export function learnFrom({ changes, answer }) {
  const did = { change: changes.some((one) => one.before), ask: Boolean(answer) };
  for (const name of Object.keys(LESSONS).filter((one) => did[one] && !learned.has(one))) {
    learned.add(name);
    remember(`learned_${name}`, '1');
  }
  drawLesson();
}
