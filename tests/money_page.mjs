import { drawMoney, connectMoney } from './money.js';
useWords('en-IN', { money_compare: '{change} {category} {delta}', money_in: 'Received', money_out: 'Spent' });
Node.prototype.style = { setProperty() {} };
let saved, body;
globalThis.request = async (url, args) => {
  assert.equal(url, '/money');
  body = args.json;
  return { batch_id: 42, changes: [] };
};
connectMoney(result => { saved = result; }, () => '2025-01-31');
// From the sidebar, before any month has been opened.
byId('open-income').click();
assert.equal(byId('money-date').value, '2025-01-31');
byId('money-item').value = 'Shop';
byId('money-amount').value = '3,000';
await byId('money-form').fire('submit');
assert.equal(body.flow, 'income');
assert.equal(body.amount, 300000);
saved = null;
const payment = { date: '2025-01-03', amount: 200 };
const bill = { ...payment, left: 50, due: payment.date, overdue: true, payments: [payment] };
const money = { months: [{ month: '2025-01', income: 100, spent: 210, stayed: -110 }],
  comparison: { change: -50, category: 'fuel', delta: 70 },
  cards: [{ card: '<img>', in_book: true, bills: [bill], unmatched: [payment] }],
  receipts: [{ ...payment, day: payment.date, item: '<script>', kind: 'salary' }] };
const found = { today: '2025-01-30', month: '2025-01', money };
drawMoney(found);
const text = n => typeof n === 'string' ? n : (n.textContent ?? '') + (n.children || []).map(text).join(' ');
const page = () => text(byId('money'));
for (const label of ['<img>', '<script>', '₹1.10', 'money_interest_note', 'cat_fuel', '₹0.50']) assert.ok(page().includes(label), label);
byId('money-add').click();
byId('money-item').value = 'Wages';
byId('money-amount').value = '10.06';
byId('money-kind').value = 'salary';
await byId('money-form').fire('submit');
assert.equal(body.amount, 1006);
assert.equal(body.date, found.today);
assert.equal(saved.batch_id, 42);
assert(saved.answer.includes('10.06') && saved.answer.includes('Wages'));
byId('money-payment').click();
byId('money-card').value = '<img>';
byId('money-card').fire('input');
byId('money-amount').value = '1';
await byId('money-form').fire('submit');
assert.equal(body.flow, 'payment');
assert.equal(body.card, '<img>');
drawMoney({ ...found, money: { months: [], comparison: { reason: 'partial' }, cards: [], receipts: [] } });
assert.ok(page().includes('money_partial'));

drawMoney(found);
byId('money-bill').click();
byId('money-card').value = 'Blue';
byId('money-amount').value = '1,500.07';
byId('money-date').value = '2025-01-15';
byId('money-due').value = '2025-01-13';
await byId('money-form').fire('submit');
assert.equal(byId('money-error').textContent, 'err_invalid');
byId('money-due').value = '2025-02-01';
const attempts = [];
globalThis.request = async (_, { json }) => {
  attempts.push(json);
  if (attempts.length === 1) throw { code: 'offline' };
  return { batch_id: 9, changes: [] };
};
await byId('money-form').fire('submit');
assert.equal(byId('money-save').textContent, 'retry');
await byId('money-form').fire('submit');
assert.deepEqual(attempts[0], attempts[1]);
assert.equal(attempts[0].amount, 150007);
byId('money-choice-0').click();
byId('money-answer').value = 'no';
byId('money-answer').fire('change');
byId('money-category').value = 'trips';
await byId('money-form').fire('submit');
assert.equal(attempts[2].category, 'trips');
assert.equal(attempts[2].in_book, false);
byId('money-add').click();
byId('money-item').value = 'Wages';
byId('money-amount').value = '५.२५';
globalThis.request = async (_, { json }) => {
  attempts.push(json);
  return json.confirmed ? { batch_id: 10, changes: [] } : { duplicates: [0] };
};
await byId('money-form').fire('submit');
assert.equal(byId('money-save').textContent, 'bill_anyway');
await byId('money-form').fire('submit');
assert.equal(saved.batch_id, 10);
assert.equal(attempts[4].amount, 525);
assert.equal(attempts[3].request_id, attempts[4].request_id);
