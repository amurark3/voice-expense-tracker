// Use the shipped words, including the month names, and inspect actual rendered text.
const content = n => typeof n === 'string' ? n : (n.textContent ?? '') + n.children.map(content).join('');
const monthRow = (month, stayed) => ({ month, stayed, income: 1000000, spent: 1000000 - stayed });
function note(now, then, delta = 0, category = 'fuel', month = '2025-11', prior = '2025-10') {
  const months = [monthRow(month, now), monthRow(prior, then)];
  const comparison = { change: now - then, category: delta ? category : null, delta };
  drawMoney({ ...found, month, money: { ...money, months, comparison } });
  return byId('money').children[0].children.find(n => n.role === 'status');
}

for (const [code, dict] of Object.entries(locales)) {
  useWords(code, dict);
  for (const [now, then, delta] of [[820000, 520000, -220000], [100, 500, 10], [0, 0, 0],
    [-109975, 3374950, -220000], [300, -200, 0], [-300, -200, 0], [-100, -300, 0], [-200, -200, 0]]) {
    const sentence = content(note(now, then, delta));
    assert.doesNotMatch(sentence, /undefined|money_|[{}+−–]|-₹/);
    for (const word of [dict.month_10, dict.month_11, '₹']) assert.ok(sentence.includes(word), sentence);
    assert.equal(sentence.includes(dict.cat_fuel), !!delta);
  }
  assert.ok(!dict.money_due_total.includes('₹') && dict.money_total.includes('(₹)'));
  assert.notEqual(dict.money_receipts, dict.money_in);
  assert.notEqual(dict.money_paid, dict.money_payment);
  assert.notEqual(dict.money_card_payments, dict.money_payment);
}
useWords('hi-IN', locales['hi-IN']);
assert.equal(content(note(820000, 520000, -220000)),
  'नवंबर में ₹8,200 बचे, अक्टूबर से ₹3,000 ज़्यादा। सबसे ज़्यादा खर्च इस पर घटा — पेट्रोल-डीज़ल, ₹2,200 कम लगे।');
useWords('en-IN', locales['en-IN']);
assert.equal(content(note(820000, 520000, -220000)),
  '₹8,200 stayed in November, ₹3,000 more than in October. Petrol and diesel fell most, by ₹2,200.');
assert.equal(content(note(500, 800, 120, 'Tea', '2026-01', '2025-12')),
  '₹5 stayed in January, ₹3 less than in December. Tea rose most, by ₹1.20.');
assert.equal(content(note(800, 800)), '₹8 stayed in November, the same as in October.');
assert.equal(content(note(-109975, 3374950)),
  'In November you spent ₹1,099.75 more than came in, but in October you had ₹33,749.50 left.');
assert.equal(content(note(500, -100)), 'You had ₹5 left in November, but in October you spent ₹1 more than came in.');
assert.equal(content(note(-500, -100)), 'In both months you spent more than came in: ₹5 more in November, ₹1 more in October.');
const unsafe = '<img src=x>{delta}';
const custom = note(500, 0, 250, unsafe).children.find(n => n.tag === 'bdi');
assert.deepEqual(custom.children, [unsafe]);
assert.equal(custom['data-name'], unsafe);

const cleared = { ...bill, amount: 300050, left: 0, overdue: false, extra: 50 };
const paidCard = { ...money.cards[0], bills: [cleared] };
drawMoney({ ...found, money: { ...money, cards: [paidCard] } });
assert.equal(content(byId('money-receipts').children[0]), 'What came in');
const accountText = content(byId('money-account-0'));
assert.match(accountText, /Total due ₹3,000.50/);
assert.match(accountText, /Paid so far/);
assert.match(accountText, /Paid extra ₹0.50/);
assert.equal(accountText.match(/Paid in full/g).length, 2);
assert.doesNotMatch(accountText, /Left to pay|\(₹\)/);
assert.equal(content(byId('money-part-0')), 'Record a payment');
byId('money-bill').click();
assert.match(content(byId('money-fields')), /Total due \(₹\)/);
