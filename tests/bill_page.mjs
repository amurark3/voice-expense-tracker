import assert from 'node:assert/strict';
import { connectBills } from './bill.js';
import { useWords } from './i18n.js';
import { byId } from './dom.js';

const nodes = {};
class Node {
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
byId('icon-ring').content = { firstElementChild: { cloneNode: () => new Node('ring') } };
useWords('en-IN', { bill_save: 'Save {amount}', bill_items: '{count} items', bill_item: '{count} item',
  bill_extras: 'Adjustments {amount}', cat_fuel: 'Fuel' });
const draft = {
  today: '2026-12-26', shop: '<img onerror=x>', date: '2026-12-26', total: 120000, check: ['date'],
  category: 'fuel', suggested: 'fuel', items: [{ name: 'Tea', amount: 120000, check: true }],
};
let saved, manual = 0, failure, pending, cancelled = 0, polls = 0;
const writes = [];
const response = data => ({ json: async () => ({ success: true, data }) });
globalThis.fetch = async (url, options) => {
  if (url === '/api/bills/save') {
    writes.push(JSON.parse(options.body));
    if (writes.length === 1) return response({ duplicate: true, mismatch: true });
    if (writes.length === 2) throw Error('offline');
    return response({ batch_id: 44, changes: [{}] });
  }
  if (options.method === 'DELETE') { cancelled++; return response(null); }
  if (url === '/api/bills') {
    if (failure) return { json: async () => ({ error: { code: failure } }) };
    return response({ job: 'test' });
  }
  assert.equal(url, '/api/bills/test');
  if (pending) return pending;
  if (!polls++) return response({ waiting: true });
  return response(draft);
};
connectBills({ openAdd: () => manual++, onDone: value => { saved = value; } });
const at = name => byId('bill-' + name);
const tick = () => new Promise(resolve => setImmediate(resolve));
const pick = async () => {
  byId('open-bill').click();
  assert.ok(at('file').clicked);
  at('file').files = [new Blob(['jpeg'], { type: 'image/jpeg' })];
  at('file').fire('change');
  await tick();
};
const edit = (field, value) => {
  at(field).value = value;
  at('form').fire('input');
};
const submit = async () => { at('form').fire('submit'); await tick(); };
await pick();
assert.ok(at('sheet').open);
assert.equal(at('status').textContent, 'bill_wait');
await new Promise(resolve => setTimeout(resolve, 3400));
assert.equal(at('shop').value, draft.shop);
assert.equal(at('date')['aria-describedby'], 'bill-check');
assert.equal(at('save').textContent, 'Save ₹1,200');
assert.equal(at('category').tag, 'select');
assert.equal(at('category').value, 'fuel');
assert.ok(at('category').children.some(option => option.children[0] === 'Fuel'));
assert.equal(at('details').children[0].children[0], '1 item');
assert.ok(!at('details').open);
assert.equal(writes.length, 0);
edit('mode', 'equal');
edit('people', '४');
assert.equal(at('save').textContent, 'Save ₹300');
edit('mode', 'mine');
edit('share', '1201');
await submit();
assert.equal(writes.length, 0);
edit('share', '300');
edit('date', '2026-12-27');
await submit();
assert.equal(writes.length, 0);
edit('date', '2026-12-25');
edit('shop', 'Asha');
edit('category', 'groceries');
edit('amount-0', '1199');
assert.equal(at('warning').textContent, '');
edit('amount-0', '');
assert.equal(at('warning').textContent, '');
edit('amount-0', '300');
assert.equal(at('warning').textContent, 'bill_mismatch');
await submit();
assert.match(at('warning').textContent, /bill_duplicate/);
assert.match(at('warning').textContent, /bill_mismatch/);
assert.match(at('warning').textContent, /bill_confirm/);
assert.equal(writes[0].category, 'groceries');
assert.ok(!saved);
await submit();
assert.ok(at('sheet').open);
await submit();
assert.equal(writes.length, 3);
assert.equal(writes[0].share, 30000);
assert.deepEqual(writes[0].items, [30000]);
assert.equal(writes[1].confirmed, true);
assert.deepEqual(writes[1], writes[2]);
assert.equal(saved.batch_id, 44);
assert.equal(at('sheet').open, false);
failure = 'limit';
await pick();
assert.equal(at('status').textContent, 'err_limit');
at('manual').click();
assert.equal(manual, 1);
failure = null;
let release;
pending = new Promise(resolve => { release = resolve; });
await pick();
at('cancel').click();
release(response(draft));
await tick();
assert.equal(cancelled, 1);
assert.equal(at('sheet').open, false);
pending = response({ reason: 'bill_unpaid' });
await pick();
assert.equal(at('status').textContent, 'bill_unpaid');
assert.ok(at('manual').hidden);
assert.equal(at('review').children.length, 0);

const { review, values } = await import('./bill_review.js');
const five = { ...draft, customs: ['School rides'], total: 52500, check: [], extras: 2500, has_extras: true,
  items: [15238, 20000, 7619, 2381, 4762].map(amount => ({ name: 'Food', amount, check: true })) };
const descendants = node => [node, ...(node.children ?? []).flatMap(descendants)];
const tree = descendants(review(five));
assert.ok(globalThis.askedForNames);
assert.equal(at('category').children[0]['data-name'], 'School rides');
assert.ok(tree.indexOf(at('save')) < tree.indexOf(at('details')));
assert.equal(at('details').tag, 'details');
assert.equal(at('details').children[0].children[0], '5 items');
assert.ok(!tree.includes(at('check')));
assert.equal(tree.filter(x => x === 'field_item').length, 1);
assert.ok(at('name-2')['aria-label'] || at('name-2')['aria-labelledby']);
assert.ok(!at('name-2')['aria-describedby']);
assert.ok(tree.includes('Adjustments ₹25'));
assert.equal(values(five).fields.extras, 2500);
assert.equal(values(five).fields.category, undefined);
assert.equal(at('warning').textContent, '');
assert.ok(!at('details').open);
review({ ...five, total: 53000 });
assert.ok(at('details').open);
review({ ...five, total: 53000, incomplete: true });
assert.ok(!at('details').open);

const { readBill } = await import('./bill_api.js');
const timers = new Map();
const realTimeout = globalThis.setTimeout, realClear = globalThis.clearTimeout;
globalThis.setTimeout = (run, delay) => { timers.set(delay, run); return delay; };
globalThis.clearTimeout = delay => timers.delete(delay);
let attempts = 0, uploads = 0;
const regularFetch = globalThis.fetch;
globalThis.fetch = async (url, options) => {
  if (url === '/api/bills') { uploads++; return response({ job: 'retry' }); }
  if (++attempts < 3) throw Error('lost reply');
  return response(draft);
};
await pick();
assert.ok(timers.has(120000));
timers.get(15000)();
assert.equal(at('status').textContent, 'bill_still');
for (let i = 0; i < 2; i++) { timers.get(3000)(); await tick(); }
assert.equal(attempts, 3);
assert.equal(uploads, 1);
assert.equal(at('status').textContent, '');
assert.ok(!timers.has(120000) && !timers.has(15000));
at('cancel').click();
globalThis.fetch = regularFetch;
globalThis.setTimeout = realTimeout;
globalThis.clearTimeout = realClear;
const large = { size: 3 * 1024 * 1024, type: 'image/jpeg' };
let released = 0, encoded = new Blob(['small']);
globalThis.createImageBitmap = async () => ({ width: 4000, height: 3000, close: () => released++ });
const canvas = {
  getContext: () => ({ fillRect() {}, drawImage() {} }),
  toBlob(done, type) { assert.equal(type, 'image/jpeg'); done(encoded); },
};
document.createElement = () => canvas;
assert.deepEqual(await readBill(large, new AbortController()), { reason: 'bill_unpaid' });
assert.deepEqual([canvas.width, canvas.height, released], [2000, 1500, 1]);
encoded = null;
assert.deepEqual(await readBill(large, new AbortController()), { reason: 'bill_format' });
assert.equal(released, 2);
assert.deepEqual(await readBill({ ...large, type: 'image/gif' }, new AbortController()), { reason: 'bill_format' });
