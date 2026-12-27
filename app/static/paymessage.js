// Reduce a short notification to editable fields. Never return the text or an account identifier.
const STOP = [
  /\b(?:paid|sent|debited|spent|charged)\s*\?|\b(?:alert|sms|message|notification) sent|\bsent (?:a |an )?(?:message|notification|sms|alert|reminder)\b/i,
  /\b(otp|o\.t\.p|one[ -]?time|passcode|password|pin|verification code|cvv|collect|requests?|requested|approve|accept)\b/i,
  /\b(fail\w*|unsuccessful|declin\w*|pending|process\w*|initiated|in progress|unknown|rejected|cancel\w*|incomplete|timed? out|timeout|denied|blocked|hold|on hold|unsuccessful|awaiting)\b/i,
  /\b(revoked|cash[ -]?back|offer\w*|rewards?|earn|get|discount|win|won|save[ds]?|voucher|coupon|reminder|due|overdue|outstanding)\b|%\s*off/i,
  /\b(will|would|shall|may|might|could|scheduled|upcoming|tomorrow|to be|about to|pre[ -]?debit|if (?:any )?(?:amount|money|debited)|not (?:been |yet |be |successfully )?(?:paid|sent|debited|charged|successful|completed)|no money|insufficient|in case|if debited|hasn.t been|wasn.t|isn.t|not processed|not gone through|couldn.t|dispute raised|unpaid|expiry|expired)\b/i,
  /\b(?:mandate|autopay|auto debit)\b.*\b(?:set[ -]?up|registered|created|approved|activated|registration|authori[sz]ed|scheduled)\b/i,
  /\bwithdraw\w*|\batm\b|\bcash (?:wdl|w\/d)\b/i, // Cash is not spent yet.
  /\bwe(?:.ve| have)? received\b|\breceived (?:with thanks|(?:your|a) payment|from you)\b|\b(?:thank you|thanks) for (?:your |the )?payment\b/i,
  /असफल|विफल|लंबित|नहीं|अनुरोध|रद्द|अयशस्वी|ব্যর্থ|ফেরত|বাতিল|નિષ્ફળ|રદ થય|ਅਸਫਲ|ਰੱਦ|ବିଫଳ|ବାତିଲ|தோல்வி|நிலுவை|ரத்து|విఫల|రద్దు|ವಿಫಲ|ರದ್ದು|പരാജയ|റദ്ദാ/u,
];
const BACK = /\b(?:revers\w*|refund\w*|return\w*|chargeback)\b|वापस|परतावा|ফেরত/iu;
const CAME_BACK = /\b(?:refunded|reversed|returned|credited|received)\b/i;
const SELF = /\bself(?:[ -]transfer)?\b|\b(?:your )?own (?:bank )?(?:a\/c|account|acct)\b|\bdebited (?:from |to )?(?:your |a\/c|account|acct).*\bcredited to your (?:other |own )?(?:a\/c|account|acct)\b/i;
const CARD = /\bcard bill\b|\bcredit card payment\b(?! .{0,30}\bat\b)|\bpaid to your (?:credit )?card\b|\bpayment (?:of .{1,30})?(?:is |was |has been )?(?:received|credited) (?:on|to|for|towards|in) (?:your )?.{0,30}\bcard\b/i;
const KINDS = Object.entries({
  salary: /\b(?:salary|sal(?: cr(?:edit)?)?|payroll|wages?|pension|stipend)\b|वेतन|तनख़?्वाह/iu,
  interest: /\b(?:interest|int[. ]*(?:pd|paid|cr(?:edit)?))\b|ब्याज/iu,
  gift: /\b(?:gift|shagun)\b|शगुन/iu,
  business: /\b(?:invoice|settlement|freelance)\b/i,
});
const OUT = /\b(?:debited|spent|paid|sent|charged|transferred|payment (?:was )?(?:successful|complete[dt]?|done)|payment .{1,85} (?:successful|completed)|(?:debit |credit )?card .{0,35}used (?:at|for)|purchased)\b/i;
const IN = /\b(?:received|(?:sent|paid|transferred) (?:to )?you\b|credited to your|(?:your |a\/c |account |acct )(?:(?!debited).){0,24}credited\b)/i;
const BALANCE = /\b(?:bal(?:ance)?|limit|available|avl|avail|avbl|lien|outstanding)\b[ .:-]*(?:(?:is|of|in|a\/c|amt|as on|now|xx\d+)\s*)*$/i;
const MONEY = /(?:\bdebited by (?=\d)|₹|\b(?:inr|rs\.?))\s*([\d,.]+)(?!\w)/gi;

function direction(text) {
  if (/\b(?:mandate|auto[ -]?pay)\b/i.test(text) && /\b(?:created|activated|scheduled|registered|set up)\b/i.test(text)) return null;
  if (STOP.some(pattern => pattern.test(text))) return null;
  if (CARD.test(text)) return 'card';
  if (BACK.test(text)) return CAME_BACK.test(text) && !/\b(?:in|within) \d+/i.test(text) ? 'refund' : null;
  if (SELF.test(text)) return 'self';
  const outgoing = OUT.test(text);
  if (/\b(?:sent|paid|transferred) (?:rs\.?|inr|₹)\s*[\d.,]+ to (?:you|your account)\b/i.test(text)) return 'income';
  if (/\bdebited\b.*\bcredited to (?!your\b)/i.test(text)) return 'expense';
  if (IN.test(text)) {
    if (outgoing && !/\b(?:sent|paid|transferred) (?:to )?you\b|credited to your/i.test(text)) return null;
    return 'income';
  }
  if (/\b(?:sent|paid) by\b/i.test(text)) return null;
  if (!outgoing) return /\bcredited\b/i.test(text) ? 'income' : null;
  if (/\b(?:mandate|auto[ -]?pay)\b/i.test(text) && !/\b(?:debited|charged)\b/i.test(text)) return null;
  return 'expense';
}

function price(text) {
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
  if (amounts.length) return amounts.length === 1 ? amounts[0] : null;
}

function calendar(y, m, d) {
  const value = new Date(Date.UTC(+y, m - 1, +d));
  const plain = [y, String(m).padStart(2, '0'), String(d).padStart(2, '0')].join('-');
  return !Number.isNaN(+value) && value.toISOString().slice(0, 10) === plain ? plain : '';
}

/** null when no day is named, and '' when one is that cannot be. */
function day(text) {
  const iso = text.match(/\b(20\d\d)-(\d\d)-(\d\d)\b/);
  if (iso) return calendar(...iso.slice(1));
  const found = text.match(/(?:^|[^\d.,/-])(\d{1,2})([./-])(\d{1,2})\2(\d{4}|\d{2})\b/);
  const months = 'jan feb mar apr may jun jul aug sep oct nov dec';
  const named = text.match(new RegExp('\\b(\\d{1,2})[ ./-]?(' + months.replaceAll(' ', '|') + ')[a-z]*[ ,./-]*(\\d{4}|\\d{2})\\b', 'i'));
  if (named) return calendar(named[3].padStart(4, '20'), months.split(' ').indexOf(named[2].toLowerCase()) + 1, named[1]);
  return found ? calendar(found[4].padStart(4, '20'), found[3], found[1]) : null;
}

function reference(text) {
  const labelled = /\b(?:utr|rrn|ref(?:erence)?(?:no)?|(?:txn|transaction)\s*id|upi\s*(?=[:/]))[ .:#/-]*(?:(?:no|number|id|num)[ .:#/-]*)?([a-z\d]{6,35})\b/i;
  const code = text.match(/\bUPI\/(?:DR\/|P2[AM]\/)?(\d{12})\b/i)?.[1] ?? text.match(labelled)?.[1] ?? '';
  return /[1-9]/.test(code) && !/^\d{10}$/.test(code) ? code.toUpperCase() : '';
}

const NO_NAME = /^(?:.{1,2}|\w*qr|paytm|bharatpe|gpay|phonepe|vyapar|merchant|pay)$/i; // The code on a counter, not a shop.
const KIND_WORD = /^(?:salary|sal|payroll|wages?|pension|stipend|interest)$/i;

function clean(part) {
  if (!part || /^(?:your|a\/c|account|acct|ac|card|you|upi|bank|call|report|block|pay|the|neft|imps|rtgs|ach|nach|refund|reversal|xx+)\b/i.test(part)) return '';
  const words = part.split(/\s+/).slice(0, 5);
  const kept = [];
  for (const word of words) {
    if (!/^[\p{L}\p{M}&'’-]+$/u.test(word) || /^x+$/i.test(word) || KIND_WORD.test(word)) break;
    kept.push(/^[A-Z]+$|^[a-z]+$/.test(word) ? word[0].toUpperCase() + word.slice(1).toLowerCase() : word);
  }
  const name = kept.join(' ').slice(0, 60);
  return /\p{L}/u.test(name) ? name : '';
}

/** The name to find a card by. Its number stays behind. */
const bank = text => text.match(/\b(?:hdfc|sbi|icici|axis|kotak|amex|hsbc|idfc|rbl|yes|indusind)\b/i)?.[0].toUpperCase() ?? '';

function merchant(text, flow) {
  const label = flow !== 'expense' ? /\b(?:from|by|at|for)\b/i : /\b(?:to|towards|at|payee|merchant)\b/i;
  const narration = text.match(/\bUPI\/(?:(?:DR|P2[AM])\/)?\d+\/([^/.]+)/i);
  if (narration) return clean(narration[1]);
  const wire = text.match(/\b(?:neft|imps|rtgs|ach|nach)(?: ?(?:cr|dr|inward))?[-/*:]([^.;]+)/i);
  if (wire) return wire[1].split(/[-/*:]/).map(part => /\d/.test(part) ? '' : clean(part.trim())).find(Boolean) ?? '';
  for (const part of text.split(label).slice(1)) {
    const name = part.replace(/^[\s:.-]+(?:VPA[\s:.-]+)?/i, '')
      .split(/[,;()|<>₹]|\.(?![a-z])|\b(?:via|using|on|from|has|have|is|was|to your|in your|UPI|ref(?:erence|no)?|txn|transaction|utr|rrn|avl|bal|if|not|call|for|successful\w*|bank ref|credited|as per|with|through|INR|rs)\b/i)[0];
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
  if (credited && flow === 'expense') return clean(credited[1]);
  const service = text.match(/\bfor ([\p{L}\p{M} ]+?) as per mandate/iu);
  return clean(service?.[1]);
}

export function readPayment(message) {
  if (typeof message !== 'string' || !message || message.length > 4096) return null;
  const text = message.normalize('NFKC').replace(/[\u0966-\u0d6f]/gu, c => {
    const n = (c.charCodeAt(0) - 0x966) % 128;
    return n < 10 ? String(n) : c;
  }).replace(/\s+/g, ' ').trim();
  const flow = direction(text);
  if (!flow) return null;
  const amount = price(text);
  if (amount === undefined || (!amount && !['expense', 'income'].includes(flow))) return null;
  if (flow === 'card') return { flow, amount, item: bank(text), date: day(text), reference: reference(text) };
  const draft = { flow, amount, item: merchant(text, flow), date: day(text), reference: reference(text) };
  return flow === 'income' ? { ...draft, kind: KINDS.find(([, words]) => words.test(text))?.[0] ?? null } : draft;
}

/** An evening round-up: several messages with a line of dashes between them. */
export const readPayments = text => text.split(/^\s*-{3,}\s*$/m).slice(0, 40).map(readPayment).filter(Boolean);
