// Use the shipped words, including the month names, and inspect actual rendered text.
const content = n => typeof n === 'string' ? n : (n.textContent ?? '') + n.children.map(content).join('');
for (const [code, dict] of Object.entries(locales)) {
  useWords(code, dict);
  drawMoney({ ...found, money: { ...money, cards: [], report: { income: 100, spent: 210, stayed: -110 } } });
  const report = content(byId('money').children[0]);
  for (const word of [dict.money_in, dict.money_out, dict.money_short, '₹1.10']) assert.ok(report.includes(word), report);
  assert.ok(!dict.money_due_total.includes('₹') && dict.money_total.includes('(₹)'));
  assert.notEqual(dict.money_receipts, dict.money_in);
  assert.notEqual(dict.money_paid, dict.money_payment);
  assert.notEqual(dict.money_card_payments, dict.money_payment);
}
useWords('en-IN', locales['en-IN']);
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
