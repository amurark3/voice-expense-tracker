import assert from 'node:assert/strict';
import { useWords } from './i18n.js';
import { byId } from './dom.js';

const nodes = {};
class Node {
  querySelectorAll() { return []; }
  constructor(tag) {
    this.tag = tag;
    this.value = '';
    this.children = [];
    this.on = {};
  }
  setAttribute(name, value) {
    this[name] = value;
    if (name === 'id') nodes[value] = this;
  }
  removeAttribute(name) { delete this[name]; }
  append(...parts) { this.children.push(...parts); }
  replaceChildren(...parts) { this.children = parts; }
  addEventListener(name, action) { this.on[name] = action; }
  fire(name) { return this.on[name]?.({ preventDefault() {}, target: this }); }
  click() { this.clicked = true; return this.fire('click'); }
  focus() { document.activeElement = this; }
  close() { this.open = false; this.fire('close'); }
}
globalThis.document = {
  documentElement: {}, getElementById: id => nodes[id] ??= new Node(id),
  createElement: tag => new Node(tag), querySelectorAll: () => [],
};
import { connectStatements } from './statement.js';
byId("icon-edit").content = { firstElementChild: { cloneNode: () => new Node("edit") } };
useWords('en-IN', { statement_left: '{count}/{total} {list}', money_privacy: '{reader} reads {pdf}', statement_save: 'Add {count} expenses, {amount}', statement_one: 'Add {count} expense, {amount}',
  statement_tip: '{item} {count} {amount}', statement_single: '{item} {amount}' });
const at = name => byId('statement-' + name);
const tick = () => new Promise(resolve => setImmediate(resolve));
const row = { item: '<img>', category: 'fuel', date: '2025-01-02', amount: 3450, source: 'a', selected: true };
const rows = [row, { ...row, source: 'b', selected: false, reason: 'incoming', check: true },
  { ...row, source: 'c', selected: false, reason: 'saved' }];
const writes = [];
let done, failure, pdf, polls = 0;
const response = data => ({ json: async () => ({ success: true, data }) });
globalThis.fetch = async (url, options) => {
  if (url.endsWith('/save')) {
    writes.push(JSON.parse(options.body));
    if (writes.length === 1) return response({ duplicates: [0] });
    if (writes.length === 2) throw Error();
    return response({ changes: [{}], batch_id: 4, tip: { item: 'Tea', count: 2, amount: 4000 } });
  }
  if (failure) return { json: async () => ({ error: { code: failure } }) };
  if (pdf && url === '/api/statements') return response({ job: 'local' });
  if (pdf) { assert.equal(url, '/api/statements/local'); polls++; }
  return response({ rows, customs: [], today: '2025-01-03', warning: true });
};
connectStatements(result => { done = result; });
byId('open-statement').click();
assert.ok(at('sheet').open && !at('file').clicked);
assert.equal(at('privacy').textContent, 'Sarvam reads PDF');
assert.deepEqual(at('help').children.map(step => step.children[0]), ['statement_where']);
const pick = async () => {
  at('choose').click();
  assert.ok(at('file').clicked);
  at('file').files = [new Blob(['data'])];
  at('file').fire('change');
  await tick();
};
failure = 'statement_locked';
await pick();
assert.equal(at('status').textContent, failure);
const steps = () => at('help').hidden ? [] : at('help').children.map(step => step.children[0]);
assert.deepEqual(steps(), ['statement_unlock_print', 'statement_unlock_bank']);
failure = 'statement_limit';
await pick();
assert.deepEqual(steps(), ['statement_shorter']);
failure = 'statement_format';
await pick();
assert.deepEqual(steps(), ['statement_where']);
failure = null;
await pick();
assert.equal(at('status').textContent, 'statement_warning 2/3 statement_incoming (1), statement_saved (1)');
assert.equal(at('save').textContent, 'Add 1 expense, ₹34.50');
assert.ok(!at('pick-1').checked && at('pick-2').disabled);
at('edit-0').click();
assert.equal(at('item-0').value, '<img>');
at('item-0').value = 'Tea';
at('amount-0').value = '5.001';
at('amount-0').fire('input');
at('save').click();
assert.equal(writes.length, 0);
at('amount-0').value = '5,50';
at('amount-0').fire('input');
at('save').click();
assert.equal(writes.length, 0);
at('amount-0').value = '5.50';
at('amount-0').fire('input');
at('pick-1').checked = true;
at('pick-1').fire('change');
assert.equal(at('save').textContent, 'Add 2 expenses, ₹40');
at('save').click();
at('save').click();
await tick();
assert.equal(writes.length, 1);
assert.ok(!at('pick-0').checked);
at('pick-0').checked = true;
at('pick-0').fire('change');
at('save').click();
await tick();
assert.ok(!done);
at('save').click();
await tick();
assert.equal(done.batch_id, 4);
assert.equal(done.answer, 'Tea 2 ₹40');
assert.deepEqual(writes[1], writes[2]);
assert.equal(writes[1].rows[0].item, 'Tea');
assert.ok(writes[1].rows[0].confirmed);
assert.ok(!at('sheet').open);
byId('open-statement').click();
pdf = true;
await pick();
assert.ok(polls);
at('sheet').close();

const { review, selection } = await import('./statement_review.js');
const part = { ...row, flow: 'payment', reason: 'card', card: 'Mint', category: null };
const pay = { ...row, flow: 'income', kind: 'salary' };
const draft = { cards: [], rows: [part, { ...part, source: 'other' }, pay], customs: [], today: row.date };
const mixed = review(draft);
assert.equal(mixed.list.children[0].children[0], "money_card_payments");
assert.match(mixed.save.textContent, /money_card_payments ₹69/);
assert.equal(selection(mixed), null);
assert.equal(document.activeElement, byId('money-pay-0-yes'));
const answer = byId('money-pay-0-no');
answer.checked = true;
answer.fire('change');
assert.equal(selection(mixed), null);
byId('money-pay-0-category').value = 'health';
const picked = selection(mixed);
assert.equal(picked[0].in_book, false);
assert.equal(picked[1].category, 'health');
assert.equal(picked[2].kind, 'salary');
assert.equal(picked[2].flow, 'income');
const bill = { card: 'Mint', amount: 3450, date: row.date, due: '2025-02-10' };
const statement = review({ ...draft, bill, rows: [{ ...row, flow: 'purchase' }, { ...row, flow: 'skip', reason: 'received' }] });
assert.equal(selection(statement).length, 1);
assert.deepEqual(statement.bill.read(), bill);

const different = review({ ...draft, rows: [part, { ...part, card: 'Blue' }] });
const mint = byId('money-pay-0-yes'), blue = byId('money-pay-1-no');
assert.notEqual(mint.name, blue.name);
mint.checked = true;
mint.fire('change');
assert.equal(selection(different), null);
blue.checked = true;
blue.fire('change');
byId('money-pay-1-category').value = 'fuel';
assert.deepEqual(selection(different).map(r => [r.in_book, r.category]), [[true, null], [false, 'fuel']]);
