// Banks add advice to a payment: never share a code, whom to call, what is due on the card. It says nothing about
// whether money moved, so it is taken out before the words that stop a message are looked for.
// A code that is really in the message keeps its sentence, and with it the message is left alone.
const SECRET = '(?:otps?|o\\.t\\.p|one[ -]?time[ -]?(?:password|passcode|pin)s?|passwords?|passcodes?|(?:upi |m)?pins?|cvv|verification codes?|ओटीपी|पिन)';
const SECRETS = `${SECRET}(?:(?:[ ,/&]|and|or|your|card|number|details){1,6}${SECRET}){0,6}`;
const NO_CODE = '(?!(?:(?!\\b(?:call|dial|sms|report)\\b)[^.!?\\d]){0,30}\\b\\d{4,8}\\b)';
const NOT = '(?:na|naa|nahin?|mat|न|ना|मत|नहीं|नका|नये|না|নয়|ન|નહીં|નહિ|ਨਾ|ਨਹੀਂ|வேண்டாம்|கூடாது|பகிராதீர்கள்|వద్దు|చేయవద్దు|ಬೇಡಿ|ಬಾರದು|അരുത്|ପାରିବେ ନାହିଁ|ନାହିଁ|ନ)';
const SENTENCE = '(?:[^.!?]|\\.(?=\\S))'; // A dot inside a number, a link or "a/c.no" does not end it.
const DAY = '(?:on |by |date[d:]? ?)?\\d{1,2}[ ./-]?(?:\\d{1,2}|[a-z]{3,9})[ ./-]?(?:\\d{4}|\\d{2})\\b';
const SUM = '(?:rs[.:]?|inr|₹) ?[\\d,.]*\\d';
const all = (...parts) => new RegExp(parts.join(''), 'giu');

const ADVICE = [
  all('(?:(?:will|should|must|would|please|kindly) )?\\b(?:never|without|nobody|(?:do|does|should|must|is|are|will) ?n[o\'’]t|don[\'’]?t|not to)\\b[^.!?\\d₹]{0,60}?\\b',
    SECRETS, '\\b', NO_CODE, '(?:[^.!?\\d₹]{0,20}\\b(?:with|to) (?:anyone|anybody|any one|others|strangers)(?:,? (?:even|including|not even|who|over|on)\\b[^.!?\\d₹]*)?)?'),
  all('\\b', SECRETS, '\\b(?=[^.!?\\d₹]*(?:[.!?]|$))[^.!?\\d₹]{0,30}\\b(?:never|not)\\b[^.!?\\d₹]{0,20}\\b(?:shared?|disclosed?|needed|required|asked)\\b', NO_CODE,
    '(?: (?:with|to) (?:anyone|anybody|others|receive money))?'),
  all('(?:किसी (?:के साथ|को|से) )?', SECRETS, '(?=\\s)[^.!?।\\d₹]{0,60}?\\s', NOT, '(?=[\\s.!?।]|$)', NO_CODE),
  all('\\bin case of (?:any )?(?:disputes?|quer(?:y|ies)|fraud|issues?|discrepanc(?:y|ies)|complaints?|unauthori[sz]ed)\\b'),
  all('\\byou may (?:also )?(?:call|visit|contact|check|view|download)\\b'),
  all('\\b(?:to|for) (?:report|dispute|block|cancel|stop|manage|view|know)\\b(?! rs)(?:[^.!?,]|\\.(?=\\S))*'),
  all('\\bas (?:per your request|requested)\\b'),
  all('\\bsave more\\b[^.!?\\d₹]*'),
  all('\\b(?:you(?:[\'’]ve| have)? )?(?:earned|won|got) \\d+ (?:reward |bonus |super)?(?:points?|coins?)\\b'),
];
const CARD_DUE = all('\\b(?:total|tot|min(?:imum)?|current|curr)\\.? (?:(?:amt|amount|card|payment)\\.? )?(?:due|dues|outstanding|o/s)\\b[ :.-]*(?:is )?', SUM,
  '(?:,? ?(?:payable|due) ', DAY, ')?|\\bbill due ', DAY);
const SPENT = /\b(?:spent|debited|used|charged)\b/i;
// "EMI due on 5 Dec has been debited", and "debited towards the EMI due on 5 Dec". That is not the day it was paid.
const DUE_PAID = [
  [all('\\bdue\\b(?: ', DAY, ')?(?=(?: (?:for|of|from) ', SENTENCE, '{1,60}?)? (?:has been|was|is) (?:successfully )?(?:debited|paid)\\b)'), ''],
  [all('(\\b(?:debited|paid)\\b', SENTENCE, '{0,80}\\b(?:towards|for|against)\\b', SENTENCE, '{0,40}?) dues?\\b(?: ', DAY, ')?'), '$1'],
];

/** The message without its advice, all on one line. */
export function withoutAdvice(text) {
  const plain = ADVICE.reduce((rest, advice) => rest.replace(advice, ' '), text);
  const own = plain.replace(CARD_DUE, (due, place) => (SPENT.test(plain.slice(0, place)) ? ' ' : due));
  return DUE_PAID.reduce((rest, [due, kept]) => rest.replace(due, kept), own).replace(/\s+/g, ' ').trim();
}
