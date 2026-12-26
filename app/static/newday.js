// Midnight in India, when what is left for today becomes another amount.
const DAY = 24 * 60 * 60 * 1000;
const INDIA_AHEAD = 5.5 * 60 * 60 * 1000;
const SOONEST = 5 * 60 * 1000; // between two looks, when the phone's clock is wrong
let timer = 0;

/** How long until the day after this one begins. */
export const untilNext = (day, moment) => Math.min(DAY, Math.max(SOONEST, Date.parse(day) + DAY - INDIA_AHEAD - moment));

/** job() runs once when the day is over. A later call takes the place of an earlier one. */
export function onNewDay(day, job) {
  clearTimeout(timer);
  timer = setTimeout(job, untilNext(day, Date.now()));
}
