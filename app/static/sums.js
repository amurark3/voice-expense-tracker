// The calculations behind the month view. No page and no words, so that they can be tested alone.
const DAY = 24 * 60 * 60 * 1000;
const WEEK = 7;
export const LEVELS = 4;
const OUTSTANDING = 3; // times a usual day
const HIGH_START = 0.4; // of the highest

const paise = (amount) => Math.round(amount * 100);
const isoDay = (moment) => new Date(moment).toISOString().slice(0, 10);

export const shiftDay = (day, by) => isoDay(Date.parse(day) + by * DAY);

/** The Monday a day's week begins with, as the server counts it. */
export const mondayOf = (day) => shiftDay(day, -((new Date(day).getUTCDay() + 6) % WEEK));

/** The seven days of this week with what each came to in paise, and the entries of this week and of the one before. */
export function weekOf(entries, today) {
  const monday = mondayOf(today);
  const thisWeek = entries.filter(({ date }) => date >= monday);
  const lastWeek = entries.filter(({ date }) => date < monday && date >= shiftDay(monday, -WEEK));
  const days = Array.from({ length: WEEK }, (_, index) => {
    const date = shiftDay(monday, index);
    const amount = thisWeek.filter((entry) => entry.date === date).reduce((sum, entry) => sum + paise(entry.amount), 0);
    return { date, amount, future: date > today };
  });
  const most = Math.max(...days.map(({ amount }) => amount), 1);
  return { days: days.map((day) => ({ ...day, part: day.amount / most })), thisWeek, lastWeek };
}

export function shiftMonth(month, by) {
  const first = new Date(Date.parse(`${month}-01`));
  first.setUTCMonth(first.getUTCMonth() + by);
  return isoDay(first).slice(0, 7);
}

const lengthOf = (month) => Number(shiftDay(`${shiftMonth(month, 1)}-01`, -1).slice(8));

/** One for every day of the month. level: how strong its colour is, from 0 without spending to LEVELS.
 * A single rent day may not leave every other day pale, so the colour is full from three times a usual day on. */
export function calendar({ month, days, today }) {
  const amounts = new Map(days.map(({ date, amount }) => [date, amount]));
  const sorted = [...amounts.values()].sort((a, b) => a - b);
  const usual = sorted[Math.floor((sorted.length - 1) / 2)];
  const full = Math.max(0, ...sorted.filter((amount) => amount <= usual * OUTSTANDING));
  return Array.from({ length: lengthOf(month) }, (_, index) => {
    const date = `${month}-${String(index + 1).padStart(2, '0')}`;
    const amount = amounts.get(date) ?? 0;
    const level = amount ? Math.min(LEVELS, Math.ceil((amount / full) * LEVELS)) : 0;
    return { date, number: index + 1, amount, level, future: date > today };
  });
}

/** Sorted by amount, as they arrive, in paise. part: the length of the bar; then: where the month before stood.
 * before: { category: paise }, or null without a month to compare with. */
export function shares(categories, before) {
  const rows = categories.map(({ category, amount }) => ({ category, amount: paise(amount), then: before && (before[category] ?? 0) }));
  const widest = Math.max(...rows.map((row) => Math.max(row.amount, row.then ?? 0)));
  return rows.map((row) => ({ ...row, part: row.amount / widest, thenPart: (row.then ?? 0) / widest }));
}

/** Round amounts for the lines of a chart, from the lowest to the highest. It begins above 0 only where both lines
 * begin high, as after rent on the first: then what came later would lie flat at the top. */
export function gridLines(lowest, highest) {
  const isHigh = lowest > highest * HIGH_START;
  const room = Math.max(1, (isHigh ? highest - lowest : highest) / 2);
  const unit = 10 ** Math.floor(Math.log10(room));
  const step = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((size) => size * unit >= room) * unit;
  const start = isHigh ? Math.floor(lowest / step) * step : 0;
  const lines = [start];
  while (lines.at(-1) < highest) lines.push(lines.at(-1) + step);
  return lines;
}

/** The day numbers to write below a chart: one a week, except where an important one needs the room. */
export function marks(length, important) {
  const weekly = Array.from({ length: Math.ceil(length / WEEK) }, (_, week) => 1 + week * WEEK);
  const free = weekly.filter((number) => number <= length && important.every((one) => Math.abs(one - number) > 3));
  return [...free, ...important].sort((a, b) => a - b);
}

/** Where the days of a month begin in a week from Sunday to Saturday. */
export const weekStart = (month) => new Date(`${month}-01`).getUTCDay();

/** Whether the entries at hand are fewer than those behind the amount. */
export const isCut = (entries, amount) => entries.reduce((sum, entry) => sum + paise(entry.amount), 0) < paise(amount);

/** The earliest of the days, when the list of this week and the last does not reach back to it. */
export function beyondList(dates, today) {
  const [earliest] = [...dates].sort();
  return earliest < shiftDay(mondayOf(today), -WEEK) ? earliest : null;
}
