// Reduce a short notification to editable fields. Never return the text or an account identifier.
import { withoutAdvice } from './payadvice.js';
import { hideNames, showNames, withoutPromotion } from './paypromo.js';

const STOP = [
  /\b(?:paid|sent|debited|spent|charged)\s*\?|\b(?:alert|sms|message|notification) sent|\bsent (?:a |an )?(?:message|notification|sms|alert|reminder)\b/i,
  /\b(otp|o\.t\.p|one[ -]?time|passcode|password|pin|verification code|cvv|code(?: is)?[ :]*\d{4,8}|collect|requests?|requested|approve|accept)\b/i,
  /\b(fail\w*|unsuccessful|declin\w*|pending|process(?!ed\b)\w*|initiated|in progress|unknown|rejected|cancel\w*|incomplete|timed? out|timeout|denied|blocked|hold|on hold|unsuccessful|awaiting)\b/i,
  /\b(revoked|cash[ -]?back|offer\w*|rewards?|earn|get|discount|win|won|save[ds]?|voucher|coupon|reminder|due|overdue|outstanding)\b|%\s*off/i,
  /\b(will|would|shall|may (?:also |not )?(?:be|have|get|take|attract|incur)|might|could|can be|must be|should be|scheduled|upcoming|tomorrow|to be|about to|pre[ -]?debit|if (?:any )?(?:amount|money|debited)|not (?:been |yet |be |successfully )?(?:paid|sent|debited|charged|successful|completed)|no money|insufficient|in case|if debited|hasn.t been|wasn.t|isn.t|not processed|not gone through|couldn.t|dispute raised|unpaid|expiry|expired)\b/i,
  /\b(?:mandate|autopay|auto debit)\b.*\b(?:set[ -]?up|registered|created|approved|activated|registration|authori[sz]ed|scheduled)\b/i,
  /\b(?:last|previous) (?:week|month|year|payment|order|purchase)\b|\bso far\b/i,
  /\bwe(?:.ve| have)? received\b|\breceived (?:with thanks|(?:your|a) payment|from you)\b|\b(?:thank you|thanks) for (?:your |the )?payment\b/i,
  /असफल|विफल|लंबित|नहीं|अनुरोध|रद्द|अयशस्वी|ব্যর্থ|ফেরত|বাতিল|નિષ્ફળ|રદ થય|ਅਸਫਲ|ਰੱਦ|ବିଫଳ|ବାତିଲ|தோல்வி|நிலுவை|ரத்து|విఫల|రద్దు|ವಿಫಲ|ರದ್ದು|പരാജയ|റദ്ദാ/u,
];
const BACK = /\b(?:revers\w*|refund\w*|return\w*|chargeback)\b|वापस|परतावा|ফেরত/iu;
const CAME_BACK = /\b(?:refunded|reversed|returned|credited|received)\b/i;
const SELF = /\bself(?:[ -]transfer)?\b|\b(?:your )?own (?:bank )?(?:a\/c|account|acct)\b|\bdebited (?:from |to )?(?:your |a\/c|account|acct).*\bcredited to your (?:other |own )?(?:a\/c|account|acct)\b/i;
const CARD = /\bcard (?:[x*•\d]+ )?bill\b|\bcredit card payment\b(?! .{0,30}\bat\b)|\bpaid to your (?:credit )?card\b|\bpayment (?:of .{1,30})?(?:is |was |has been )?(?:received|credited) (?:on|to|for|towards|in) (?:your )?.{0,30}\bcard\b/i;
// It may be a card bill or something bought there. Only the person knows.
const DOUBT = /\b(?:to|towards|for|at)[ :]+(?:vpa )?cred\b|\/cred\b|\bcred(?:\.\w+)+@|\bbill ?desk\b.{0,30}\bcards?\b|\bcards?\b.{0,20}\bbill ?desk\b|\b(?:to|towards|for) (?:your )?(?!debit)[a-z]+(?: bank)? (?:credit )?card\b(?!.{0,40}\bat\b)/i;
// Cash is not spent yet.
const CASH = /\bwithdraw(?:n|al)\b(?!.{0,12}\blimit)|\bcash (?:wdl|w\/d)\b|\batm\b(?![ /-]*(?:cum|card|debit)\b)/i;
const TAKEN = /\bwithdrawn\b|\b(?:withdrawal|wdl|w\/d)\b.{0,60}\b(?:a\/c|acct|ac|account|card|successful)\b|\b(?:debited|spent|used|dr)\b/i;
const KINDS = Object.entries({
  salary: /\b(?:salary|sal(?: cr(?:edit)?)?|payroll|wages?|pension|stipend)\b|वेतन|तनख़?्वाह/iu,
  interest: /\b(?:interest|int[. ]*(?:pd|paid|cr(?:edit)?))\b|ब्याज/iu,
  gift: /\b(?:gift|shagun)\b|शगुन/iu,
  business: /\b(?:invoice|settlement|freelance)\b/i,
});
const OUT = /\b(?:debited|deducted|spent|paid|sent|charged|transferred|payment (?:was )?(?:successful|complete[dt]?|done)|payment .{1,85} (?:successful|completed)|(?:debit |credit )?card .{0,35}used (?:at|for)|purchased|processed successfully|successfully processed)\b|\bdr\.? from\b|^(?:[a-z]+ bank: )?debit (?:inr|rs\.?|₹) ?\d/i;
const IN = /\b(?:received|(?:sent|paid|transferred) (?:to )?you\b|credited to your|(?:your |a\/c |account |acct )(?:(?!debited).){0,24}credited\b)/i;
const BALANCE = /\b(?:(?:avl|avlbl|avbl|avail|aval|total|new)?(?:bal(?:ance)?|limit|lmt)|(?:avl|avlbl|avbl|avail|aval)\.? amt|available|avl|avlbl|avail|avbl|aval|lien|outstanding)\b[ .:-]*(?:(?:is|of|in|a\/c|amt|as on|now|xx\d+)[\s.:-]*)*$/i;
const MONEY = /(?:\bdebited by (?=\d)|₹|\b(?:inr|rs[.:]?))\s*([\d,.]+)(?!\w)/gi;

function direction(text) {
  if (/\b(?:mandate|auto[ -]?pay)\b/i.test(text) && /\b(?:created|activated|scheduled|registered|set up)\b/i.test(text)) return null;
  if (STOP.some(pattern => pattern.test(text))) return null;
  if (CARD.test(text)) return 'card';
  if (BACK.test(text)) return CAME_BACK.test(text) && !/\b(?:in|within) \d+/i.test(text) ? 'refund' : null;
  if (SELF.test(text)) return 'self';
  if (CASH.test(text)) return TAKEN.test(text) && !/\b(?:credited|deposit\w*)\b/i.test(text) ? 'cash' : null;
  const outgoing = OUT.test(text);
  if (/\b(?:sent|paid|transferred) (?:rs\.?|inr|₹)\s*[\d.,]+ to (?:you|your account)\b/i.test(text)) return 'income';
  if (/\bdebited\b.*\bcredited to (?!your\b)/i.test(text)) return DOUBT.test(text) ? 'doubt' : 'expense';
  if (IN.test(text)) {
    if (outgoing && !/\b(?:sent|paid|transferred) (?:to )?you\b|credited to your/i.test(text)) return null;
    return 'income';
  }
  if (/\b(?:sent|paid) by\b/i.test(text)) return null;
  if (!outgoing) return /\bcredited\b/i.test(text) ? 'income' : null;
  if (/\b(?:mandate|auto[ -]?pay)\b/i.test(text) && !/\b(?:debited|charged)\b/i.test(text)) return null;
  return DOUBT.test(text) ? 'doubt' : 'expense';
}

const FOREIGN = /\b(?:usd|eur|gbp|aed|sgd|aud|cad|jpy|thb|myr|sar|qar|chf|cny|npr|lkr|bdt) ?\d|[$€£] ?\d/i;
const LAKHS = /(?:₹|\b(?:inr|rs\.?)) ?[\d,.]+ ?(?:lakhs?|lacs?|crores?|thousand|k)\b/i;

/** undefined when none is named, null when only the person can tell. */
function price(text) {
  if (FOREIGN.test(text) || LAKHS.test(text)) return null;
  const amounts = [];
  for (const match of text.matchAll(MONEY)) {
    if (BALANCE.test(text.slice(0, match.index))) continue;
    const value = match[1].replace(/[.,]$/, '');
    if (!/^(?:\d+|\d{1,2}(?:,\d\d)*,\d{3}|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?$/.test(value)) return;
    const [whole, part = ''] = value.replaceAll(',', '').split('.');
    const amount = Number(whole) * 100 + Number(part.padEnd(2, '0'));
    if (!amount || amount > 100000000) return;
    amounts.push(amount);
  }
  if (amounts.length) return new Set(amounts).size === 1 ? amounts[0] : null;
}

function calendar(y, m, d) {
  const value = new Date(Date.UTC(+y, m - 1, +d));
  const plain = [y, String(m).padStart(2, '0'), String(d).padStart(2, '0')].join('-');
  return !Number.isNaN(+value) && value.toISOString().slice(0, 10) === plain ? plain : '';
}

/** A day without its year is the last one that has come. */
function latest(d, m) {
  const now = new Date(Date.now() + 19800000).toISOString().slice(0, 10);
  const day = calendar(now.slice(0, 4), m, d);
  return day > now ? calendar(String(now.slice(0, 4) - 1), m, d) : day;
}

/** null when no day is named, and '' when one is that cannot be. */
function day(text) {
  const iso = text.match(/\b(20\d\d)([-:/])(\d\d)\2(\d\d)\b/);
  if (iso) return calendar(iso[1], iso[3], iso[4]);
  const found = text.match(/(?:^|[^\d.,/-])(\d{1,2})([./-])(\d{1,2})\2(\d{4}|\d{2})\b/);
  const months = 'jan feb mar apr may jun jul aug sep oct nov dec';
  const named = text.match(new RegExp('\\b(\\d{1,2})[ ./-]?(' + months.replaceAll(' ', '|') + ')[a-z]*[ ,./-]*(\\d{4}|\\d{2})\\b', 'i'));
  if (named) return calendar(named[3].padStart(4, '20'), months.split(' ').indexOf(named[2].toLowerCase()) + 1, named[1]);
  if (found) return calendar(found[4].padStart(4, '20'), found[3], found[1]);
  const short = text.match(new RegExp('\\bon (\\d{1,2})[ /-]?(\\d{1,2}|(?:' + months.replaceAll(' ', '|') + ')[a-z]*)(?![\\w/:-]|\\.\\d)', 'i'));
  return short ? latest(short[1], +short[2] || months.split(' ').indexOf(short[2].slice(0, 3).toLowerCase()) + 1) : null;
}

function reference(text) {
  const labelled = /\b(?:utr|rrn|ref(?:erence)?(?:no)?|(?:txn|transaction)\s*id|upi\s*(?=[:/]))[ .:#/-]*(?:(?:no|number|id|num)[ .:#/-]*)?([a-z\d]{6,35})\b/i;
  const code = text.match(/\bUPI\/(?:DR\/|P2[AM]\/)?(\d{12})\b/i)?.[1] ?? text.match(labelled)?.[1] ?? '';
  return /[1-9]/.test(code) && !/^\d{10}$/.test(code) ? code.toUpperCase() : '';
}

const NO_NAME = /^(?:.{1,2}|\w*qr|paytm|bharatpe|gpay|phonepe|vyapar|merchant|pay)$/i; // The code on a counter, not a shop.
const KIND_WORD = /^(?:salary|sal|payroll|wages?|pension|stipend|interest)$/i;

function clean(part) {
  if (!part || /^(?:your|a\/c|account|acct|ac|card|you|upi|bank|call|report|block|pay|neft|imps|rtgs|ach|nach|refund|reversal|xx+)\b/i.test(part)) return '';
  if (/^the (?![A-Z])/.test(part)) return '';
  const words = showNames(part).replace(/(\S) (?:subscription|(?:bill )?payment|auto[ -]?pay)$/i, '$1').split(/\s+/).slice(0, 5);
  const kept = [];
  for (const word of words) {
    if (!/^[\p{L}\p{M}&'’-]+$/u.test(word) || /^x+$/i.test(word) || KIND_WORD.test(word)) break;
    kept.push(/^[A-Z]+$|^[a-z]+$/.test(word) ? word[0].toUpperCase() + word.slice(1).toLowerCase() : word);
  }
  const name = kept.join(' ').slice(0, 60);
  return /\p{L}/u.test(name) ? name : '';
}

const BANK = '\\b(hdfc|sbi|icici|axis|kotak|amex|hsbc|idfc|rbl|yes|indusind)\\b';
/** The bank of the card, which need not be the one of the account that paid. Its number stays behind. */
const bankOf = text => (text.match(new RegExp(BANK + '(?: bank)?(?: first)?(?: bank)? (?:credit )?card', 'i'))?.[1] ?? '').toUpperCase();
/** The name to find a card by. */
const bank = text => bankOf(text) || (text.match(new RegExp(BANK, 'i'))?.[1] ?? '').toUpperCase();

// Where a name ends.
const CUT = /[,;()|<>₹]|\.(?![a-z])|\b(?:via|using|on|from|has|have|is|was|to your|in your|UPI|ref(?:erence|no)?|txn|transaction|utr|rrn|avl|bal|if|not|never|call|for|successful\w*|bank ref|credited|as per|with|through|debited|paid|thru|INR|rs)\b/i;

const SERVICE = /\bfor ([\p{L}\p{M} ]+?) (?:as per|via|through)(?: upi| your)* (?:mandate|auto[ -]?pay)/iu;
const REGULAR = /\b(?:auto[ -]?pay|mandate|subscription) (?:for|of|to|towards) ([\p{L}\p{M}\u2060&+ ]+?)(?= (?:of|for|rs|inr|on|from|is|was|has|via|successful\w*)\b| ?[₹.,;]|$)/iu;
const FOR = /\b(?:debited|charged|paid|payment|deducted)\b.{0,60}?\bfor (?!rs\b|inr\b|₹|upi|txn|transaction|purchase|payment|bill|emi|loan|using|a\b|an\b|this|auto)([\p{L}].*)/iu;

function merchant(text, flow) {
  const label = flow === 'income' || flow === 'refund' ? /\b(?:from|by|at|for)\b/i : /\b(?:to|towards|at|payee|merchant)\b/i;
  const narration = text.match(/\bUPI\/(?:(?:DR|P2[AM])\/)?\d+\/([^/.]+)/i);
  if (narration) return clean(narration[1].split(CUT)[0].trim());
  const wire = text.match(/\b(?:neft|imps|rtgs|ach|nach)(?: ?(?:cr|dr|inward))?[-/*:]([^.;]+)/i);
  if (wire) return wire[1].split(/[-/*:]/).map(part => /\d/.test(part) ? '' : clean(part.trim())).find(Boolean) ?? '';
  const regular = text.match(REGULAR) ?? text.match(SERVICE);
  if (regular) return clean(regular[1]);
  for (const part of text.split(label).slice(1)) {
    const name = part.replace(/^[\s:.-]+(?:VPA[\s:.-]+)?/i, '')
      .split(CUT)[0];
    if (name.includes('@')) break;
    const found = clean(name.trim());
    if (found) return found;
  }
  const address = text.match(/(?:^|[\s:(])([a-z][\w.-]*)@[a-z]+/i);
  if (address) {
    const name = clean(address[1].replace(/[\d._-]+/g, ' ').trim());
    return NO_NAME.test(name) ? '' : name;
  }
  const credited = text.match(/[;,]\s*([\p{L}\p{M} &]+?) credited\b/iu);
  if (credited && ['expense', 'doubt'].includes(flow)) return clean(credited[1]);
  const shop = text.match(/\bspent\b.*\bon (?!.{0,30}\bcard\b)([a-z][^,;.]*)/i); // "spent using card XX12 on 24-Dec-26 on Myntra"
  return clean((shop?.[1] ?? text.match(FOR)?.[1] ?? '').split(CUT)[0].trim());
}

/** The same in one line, with every script's digits as 0-9. */
const tidy = message => message.normalize('NFKC').replace(/[\u0966-\u0d6f]/gu, c => {
    const n = (c.charCodeAt(0) - 0x966) % 128;
    return n < 10 ? String(n) : c;
  }).replace(/\u2060/g, '').replace(/\s+/g, ' ').trim();

export function readPayment(message) {
  if (typeof message !== 'string' || !message || message.length > 4096) return null;
  const text = withoutPromotion(withoutAdvice(hideNames(tidy(message))));
  const flow = direction(text);
  if (!flow) return null;
  const amount = price(text);
  if (amount === undefined || (!amount && !['expense', 'income', 'cash'].includes(flow))) return null;
  if (flow === 'card') return { flow, amount, item: bank(text), date: day(text), reference: reference(text) };
  if (flow === 'cash') return { flow, amount, item: '', date: day(text), reference: reference(text) };
  const draft = { flow, amount, item: merchant(text, flow), date: day(text), reference: reference(text) };
  return flow === 'income' ? { ...draft, kind: KINDS.find(([, words]) => words.test(text))?.[0] ?? null }
    : flow === 'doubt' ? { ...draft, card: bankOf(text) } : draft;
}

const MOST = 40;

/** An evening round-up: several messages with a line of dashes between them. left: how many payments did not fit. */
export function readPayments(text) {
  const found = text.split(/^\s*-{3,}\s*$/m).map(readPayment).filter(Boolean);
  return { drafts: found.slice(0, MOST), left: Math.max(0, found.length - MOST) };
}
