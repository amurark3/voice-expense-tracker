// The rules for a recording or sentence whose reply never came: it may or may not have been saved.
import { indiaDay } from './format.js';

const BY_ITSELF = 5 * 60 * 1000;
const QUESTION_LASTS = 5 * 60 * 1000;

/** A new thing to send. Sent again, it is the same turn, with the same request_id inside send(). */
export const newTurn = (send, answering) => ({ send, answering, since: Date.now(), tried: false });

/** "Chai 40" said yesterday would be saved as today's, and an answer means nothing without its question. */
export function isTooOld({ since, answering }) {
  return indiaDay(since) !== indiaDay(Date.now()) || (answering && Date.now() - since > QUESTION_LASTS);
}

/** Once, soon, and never while a sheet is open: the user may be typing the same expense there. */
export function maySendItself({ code, tried, since }) {
  return code === 'offline' && !tried && Date.now() - since < BY_ITSELF && !document.querySelector('dialog[open]');
}

/** Filled in while looking at what got lost, the form replaces it. Otherwise only the user may send it again. */
export function afterForm(lost, { changes }, slip) {
  const added = changes.some((change) => !change.before);
  return lost && !(added && slip === lost.slip) ? { ...lost, tried: true } : null;
}
