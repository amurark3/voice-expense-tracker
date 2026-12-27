// What a shop's name or an advertisement after a payment would otherwise make look like "not a payment".
const JOIN = '\u2060'; // Invisible. It keeps a name like "Save Mart" from being read as the word "save".
const NAME_WORDS = 'saver?s?|pin|offers?|discounts?|rewards?|coupons?|vouchers?|win|get';
const NAMED = new RegExp('(\\b(?:paid|sent|debited|spent|transferred|charged|used|payment)\\b[^!?]{0,90}?\\b(?:to|at|towards)[ :]+(?:vpa[ :]+)?' +
  "(?:[\\p{L}&'’-]+ ){0,3}?)(" + NAME_WORDS + ")(?=(?: [&\\p{L}]| on \\d|[.,]|$))", 'giu');
const VERB = /^(?:get|win|save|offer)$/; // "paid ₹99 to get 10% off". Names are written with capitals.
const SHOUTED = /^(?:GET|WIN)$/;

/** Hides words like Save, PIN and Offer when they are part of the payee's name. */
export const hideNames = text => text.replace(NAMED, (all, before, word) => {
  const others = before.split(/\b(?:to|at|towards)[ :]+(?:vpa[ :]+)?/i).pop().trim();
  const named = !others || others.split(' ').every(one => /^[^a-z]/.test(one));
  return VERB.test(word) || SHOUTED.test(word) || !named || /^[a-z]/.test(word) ? all : before + [...word].join(JOIN);
});

export const showNames = text => text.replaceAll(JOIN, '');

const PROMO = /\b(?:get|offers?|wins?|won|cash ?back|discounts?|sav(?:e|ed|ings?)|vouchers?|coupons?|rewards?|earn(?:ed)?|scratch|off|pre-?approved|eligible|apply now|convert|enjoy|flat|up ?to|t&c|refer|shop now)\b|\d ?%/i;
const PAID = /\b(?:debited|deducted|spent|paid|sent|charged|transferred|used|debit|credited|received)\b/i;
const SUM = /(?:₹|\b(?:inr|rs[.:]?)) ?\d/i;
const PLACE = /\b(?:a\/c|acct|account|card|upi|ref|to|at|towards|from|for)\b/i;
const SERIOUS = /\b(?:fail\w*|revers\w*|declin\w*|pending|refund\w*|unsuccessful|not|cancel\w*|otp|password|code \d+|request\w*)\b/i;
const complete = text => PAID.test(text) && SUM.test(text) && PLACE.test(text) && !PROMO.test(text);
// "... on 24-12-26 get 10% off", without a full stop in between.
const TAIL = /^(.*?(?:\d{1,2}[./-](?:\d{1,2}|[a-z]{3})[./-]\d{2,4}|\bref(?:erence)?(?: ?no)?[ .:]*\d{6,}))[ ,;-]+((?:get|win|earn|enjoy|save|flat|up ?to|avail|pay (?:your|via|with|using))\b.*)$/i;

/** Leaves out advertisements that follow a payment. One that comes first, or that is all there is, stays. */
export function withoutPromotion(text) {
  const [, first, tail] = text.match(TAIL) ?? [];
  if (first && complete(first) && PROMO.test(tail) && !SERIOUS.test(tail)) return first;
  let kept = '';
  for (const sentence of text.match(/(?:[^.!?]|[.!?](?=\S))+[.!?]*\s*|[.!?]+\s*/g) ?? []) {
    if (!complete(kept) || !PROMO.test(sentence) || SERIOUS.test(sentence)) kept += sentence;
  }
  return kept.trim();
}
