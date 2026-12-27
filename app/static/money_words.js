import { rupees } from './format.js';
import { fill, t } from './i18n.js';
import { categoryNode } from './labels.js';

export const price = paise => rupees(Math.abs(paise) / 100);
const monthName = month => t(`month_${Number(month.slice(5))}`);

function balance(now, before, change) {
  if (now < 0) return before < 0 ? 'both_short' : 'now_short';
  if (before < 0) return 'was_short';
  if (change === 0) return 'equal';
  return change > 0 ? 'more' : 'less';
}

// The report only compares complete, consecutive months, newest first.
export function compare({ reason, category, change, delta }, [now, before]) {
  if (reason) return [t(`money_${reason}`)];
  const key = balance(now.stayed, before.stayed, change);
  const sentence = fill(`money_${key}`, {
    now: monthName(now.month), then: monthName(before.month),
    amount: price(now.stayed), previous: price(before.stayed), change: price(change),
  });
  if (!category || !delta) return [sentence];
  const [start, end] = fill(delta > 0 ? 'money_rose' : 'money_fell', {
    category: '{category}', delta: price(delta),
  }).split('{category}');
  return [sentence + ' ' + start, categoryNode('bdi', category), end];
}

export const outstanding = amount => amount === 0 ? t('money_full') : t('money_left') + ' ' + price(amount);
