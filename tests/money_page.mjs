import { drawMoney, connectMoney } from './money.js';
useWords('en-IN', { money_compare: '{change} {category} {delta}', money_in: 'Received', money_out: 'Spent' });
Node.prototype.style = { setProperty() {} };
let saved, body;
globalThis.request = async (url, args) => {
  assert.equal(url, '/money');
  body = args.json;
  return { batch_id: 42, changes: [] };
};
connectMoney(result => { saved = result; });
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
byId('money-payment').click();
byId('money-card').value = '<img>';
byId('money-card').fire('input');
byId('money-amount').value = '1';
await byId('money-form').fire('submit');
assert.equal(body.flow, 'payment');
assert.equal(body.card, '<img>');
drawMoney({ ...found, money: { months: [], comparison: { reason: 'partial' }, cards: [], receipts: [] } });
assert.ok(page().includes('money_partial'));
