// The calculations behind the month view. No page and no words, so that they can be tested alone.
const DAY = 24 * 60 * 60 * 1000;
const LIST_DAYS = 14; // how far back the main list goes
const WEEK = 7;

const paise = (amount) => Math.round(amount * 100);
const isoDay = (moment) => new Date(moment).toISOString().slice(0, 10);

export const shiftDay = (day, by) => isoDay(Date.parse(day) + by * DAY);

export function shiftMonth(month, by) {
  const first = new Date(Date.parse(`${month}-01`));
  first.setUTCMonth(first.getUTCMonth() + by);
  return isoDay(first).slice(0, 7);
}

const lengthOf = (month) => Number(shiftDay(`${shiftMonth(month, 1)}-01`, -1).slice(8));

/** One for every day of the month. part is its height as a share of the highest. */
export function columns({ month, days, today }) {
  const amounts = new Map(days.map(({ date, amount }) => [date, amount]));
  const highest = Math.max(0, ...amounts.values());
  return Array.from({ length: lengthOf(month) }, (_, index) => {
    const date = `${month}-${String(index + 1).padStart(2, '0')}`;
    const amount = amounts.get(date) ?? 0;
    return { date, number: index + 1, amount, part: highest ? amount / highest : 0, future: date > today };
  });
}

/** Never "0%" for something that was spent, nor "100%" when there was more. */
function percent(part) {
  const rounded = Math.round(part * 100);
  if (rounded === 0) return '<1%';
  return rounded === 100 && part < 1 ? '>99%' : `${rounded}%`;
}

/** Sorted by amount, as they arrive. part is the length of the bar, percent the share of the total. */
export const shares = (categories, total) => categories.map(({ category, amount }) => ({
  category, amount, part: amount / categories[0].amount, percent: percent(amount / total),
}));

/** Which sentence compares this month with the one before, and the difference. Null when there is nothing to say. */
export function comparison({ month, last, total, previous }) {
  if (previous === null || !total) return null;
  const difference = paise(total) - paise(previous);
  const kind = difference > 0 ? 'more' : difference < 0 ? 'less' : 'same';
  return { key: month === last ? `than_${kind}` : `than_whole_${kind}`, amount: Math.abs(difference) / 100 };
}

/** The day numbers to write below the columns: one a week, except where an important one needs the room. */
export function marks(length, important) {
  const weekly = Array.from({ length: Math.ceil(length / WEEK) }, (_, week) => 1 + week * WEEK);
  const free = weekly.filter((number) => number <= length && important.every((one) => Math.abs(one - number) > 1));
  return [...free, ...important].sort((a, b) => a - b);
}

/** What a goal leaves to spend and what that is for each of the days left, counting today. The server has the last word on it.
 * before: spent until yesterday, and today, of the same money. daily is 0 when it leaves too little to live on. */
export function goalPlan({ money, saving, until, today, before = 0, spentToday = 0 }) {
  const spend = paise(money) - paise(saving) - paise(before);
  const days = Math.round((Date.parse(until) - Date.parse(today)) / DAY) + 1;
  const aDay = (amount) => Math.floor(Math.max(0, amount) / days / 100);
  return { spend: spend / 100, daily: aDay(spend - paise(spentToday)) ? aDay(spend) : 0 };
}

/** Whether the entries at hand are fewer than those behind the amount. */
export const isCut = (entries, amount) => entries.reduce((sum, entry) => sum + paise(entry.amount), 0) < paise(amount);

/** The earliest of the days, when the main list does not reach back to it. */
export function beyondList(dates, today) {
  const [earliest] = [...dates].sort();
  return earliest < shiftDay(today, -LIST_DAYS) ? earliest : null;
}
