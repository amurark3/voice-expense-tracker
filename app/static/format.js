// Amounts, dates and categories, the way people here write them.
import { fill, language, t } from './i18n.js';
import { shownName } from './names.js';

export const CATEGORIES = [
  'chai_snacks', 'eating_out', 'groceries', 'vegetables_fruit', 'milk_dairy', 'local_travel', 'fuel', 'trips',
  'recharge_internet', 'bijli_gas_water', 'rent_society', 'house_help', 'school_tuition', 'health',
  'clothes_shopping', 'home_items', 'puja_festivals', 'gifts_shaadi', 'family_support', 'emi_loans',
  'savings_gold', 'personal_care', 'entertainment', 'other',
];
const MAX_RUPEES = 1000000;
const DAY = 24 * 60 * 60 * 1000;
const FIRST_INDIAN_ZERO = 0x966; // Each Indian script keeps its ten digits 0x80 apart from the next one's.

export function rupees(amount) {
  const digits = Number.isInteger(amount) ? 0 : 2;
  return `₹${new Intl.NumberFormat('en-IN', { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(amount)}`;
}

/** The same for the paise of the server. */
export const paiseAmount = (paise) => rupees(paise / 100);

/** A typed amount with its commas in the Indian places. Anything that is not an amount stays as it is. */
export function grouped(text) {
  const [, sign, digits, rest = ''] = String(text).match(/^(₹?\s*)([\p{Nd},]*\p{Nd}[\p{Nd},]*)(\.\p{Nd}*)?$/u) ?? [];
  if (!digits) return String(text);
  const all = [...digits.replaceAll(',', '')];
  return sign + all.map((digit, i) => {
    const after = all.length - 1 - i;
    return digit + (after >= 3 && after % 2 ? ',' : '');
  }).join('') + rest;
}

/** The digits of every Indian script as 0 to 9. */
const plainDigits = (text) => text.replace(/\p{Nd}/gu, (digit) => {
  const code = digit.codePointAt(0);
  return code < FIRST_INDIAN_ZERO ? digit : String((code - FIRST_INDIAN_ZERO) % 0x80);
});

/** A typed amount as a number, or null. Takes 1,500 and the digits of every Indian script. */
export function readAmount(text) {
  const plain = plainDigits(text).replace(/[₹,\s]/g, '');
  if (!/^\d+(\.\d{1,2})?$/.test(plain)) return null;
  const amount = Number(plain);
  return amount > 0 && amount <= MAX_RUPEES ? amount : null;
}

/** The name of a category the user made up, or null for one of the app's own. */
export const customName = (key) => (CATEGORIES.includes(key) ? null : key);

export const categoryName = (key) => (customName(key) === null ? t(`cat_${key}`) : shownName(key));

/** The calendar day in India at a moment, as the server counts it. */
export const indiaDay = (moment) => new Date(moment).toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });

/** 2026-12-25 as 25/12/2026, the way it is written here. */
export const writtenDate = (day) => day.split('-').reverse().join('/');

/** 25/12/2026, 25-12-2026 or 25.12.26 as 2026-12-25. An empty text for anything that is not a day of the calendar. */
export function readDate(text) {
  const [, date, month, year] = plainDigits(text).trim().match(/^(\d{1,2})[/.\- ](\d{1,2})[/.\- ](\d{4}|\d{2})$/) ?? [];
  if (!date) return '';
  const day = [year.padStart(4, '20'), month.padStart(2, '0'), date.padStart(2, '0')].join('-');
  const moment = new Date(day);
  return !Number.isNaN(moment.getTime()) && moment.toISOString().startsWith(day) ? day : '';
}

const dayBefore = (day) => new Date(Date.parse(day) - DAY).toISOString().slice(0, 10);

export function monthName(month) {
  const [year, number] = month.split('-').map(Number);
  return fill('month_year', { month: t(`month_${number}`), year });
}

/** Without the year, for a month beside another one. */
export const monthWord = (month) => t(`month_${Number(month.slice(5))}`);

const ENDINGS = { one: 'st', two: 'nd', few: 'rd' };

/** A day of the month inside a sentence. Only English puts an ending on it. */
export const dayNumber = (number) => (language() === 'en-IN'
  ? `${number}${ENDINGS[new Intl.PluralRules('en', { type: 'ordinal' }).select(number)] ?? 'th'}` : String(number));

export function dateName(day) {
  const [, month, date] = day.split('-').map(Number);
  return fill('date_short', { day: date, month: t(`month_${month}`) });
}

export function dayName(day, today) {
  if (day === today) return t('today');
  if (day === dayBefore(today)) return t('yesterday');
  const year = Number(day.slice(0, 4));
  const short = dateName(day);
  return day.slice(0, 4) === today.slice(0, 4) ? short : `${short} ${year}`;
}
