import assert from 'node:assert/strict';

const nodes = {};
class Node {
  constructor(tag) {
    Object.assign(this, {tag, dataset:{}, on:{}, children:[], value:'', scrollTop:0, clientHeight:200,
      style:{}, content:{firstElementChild:{cloneNode:()=>new Node('svg')}}});
  }
  setAttribute(name, value) { this[name] = value; if (name === 'id') nodes[value] = this; }
  removeAttribute(name) { delete this[name]; }
  append(...items) { this.children.push(...items); }
  prepend(...items) { this.children.unshift(...items); }
  replaceChildren(...items) { this.children = items; }
  focus() { document.activeElement = this; }
  addEventListener(name, job) { this.on[name] = job; }
  click() { return this.on.click?.({currentTarget:this}); }
  get scrollHeight() { return this.all.length * 20; }
  get all() { return [this, ...this.children.flatMap(c => c instanceof Node ? c.all : [])]; }
  get text() { return this.children.map(c => c instanceof Node ? c.text : c).join('') + (this.textContent || ''); }
  contains(node) { return this.all.includes(node); }
  getBoundingClientRect() { return {top:40,bottom:80}; }
  querySelectorAll(tag) { return this.all.filter(n=>n.tag===tag); }
  querySelector() { return null; }
}
const get = id => nodes[id] ??= new Node(id);
globalThis.document = {getElementById:get, createElement:tag=>new Node(tag), activeElement:null};
globalThis.window = {addEventListener(name, job){this[name]=job;},scrollTo(){}, confirm:()=>false};
globalThis.undos = [];
const sent = [], paths = [], settles = () => new Promise(setImmediate);
const entry = {id:1, amount:40, category:'tea', item:'<img>', date:'2026-12-24'};
const turn = {id:2, day:'2026-12-25', transcript:'<script>', kind:'saved', batch_id:7, status:'undo',
  suggestions:['Where next?'], changes:[{before:entry, after:{...entry,amount:50}}]};
const pot = {name:'<img onerror=bad>',saved:101,target:900,fixed:true,by:'2027-03-31'};
turn.income = {before:null, after:{item:'<img src=x>', kind:'salary', date:entry.date, amount:43800}};
turn.pot = {before:pot,after:{...pot,saved:256}};
const older = {...turn,id:1,day:'2026-12-24',changes:[],status:'changed',answer:'tea',
  spent:{start:entry.date,end:entry.date,total:50,count:1,category:'tea'},
  purchase:{price:40,now:{today:90,tomorrow:90,goal:50},after:{today:50,tomorrow:90,goal:50}},
  goal:{before:null,after:{first:entry.date,last:entry.date,saving:50,money:90}}};
let page = {turns:[],next:null};
globalThis.request = async (path, options) => {
  paths.push([path,options?.method]);
  if (path.includes('?')) return {turns:[older],next:null};
  if (options?.method === 'DELETE') page = {turns:[],next:null};
  return page;
};
const talk = {sendTyped(text, clear){ sent.push(text); clear(); }, syncQuestion(){}, resetHistory(){}};
const chat = part.createChat({talk, today:()=>turn.day, refresh:()=>chat.refresh(), showPicker(){}});
chat.open();
await settles();
assert(registered.isState(step));
const body = get('chat-turns'), input = get('chat-text');
const examples = body.all.filter(n=>n.tag==='button');
assert.equal(examples.length,5);
examples[0].click();
assert.equal(input.value,'chat_add');
assert.equal(sent.length,0);
get('chat-form').on.submit({preventDefault(){}});
assert.deepEqual(sent,['chat_add']);
assert.equal(input.value,'');
page = {turns:[turn],next:2};
await chat.refresh();
assert(body.text.includes('<img src=x>') && body.text.includes('₹43800') && body.text.includes('money_salary'));
assert(body.text.includes('<script>') && body.text.includes('<img>') && body.text.includes('₹50'));
assert(body.text.includes('<img onerror=bad>') && body.text.includes('₹101') && body.text.includes('₹256'));
assert(body.text.includes('₹900') && body.text.includes('2027-03-31') && body.text.includes('chat_fixed'));
assert(!body.all.some(n=>n.tag==='script' || n.tag==='img'));
body.all.find(n=>n.tag==='button' && n.text.includes('Where next?')).click();
assert.equal(input.value, '');
assert.deepEqual(sent, ['chat_add', 'Where next?']);
await get('chat-older').click();
await settles();
assert(paths.some(([p])=>p==='/chat?before=2'));
const voices = body.all.filter(n=>n.tag==='button' && n.text.includes('convo_read'));
assert.equal(voices.length,2);
voices[0].click();
await settles();
assert(paths.some(([p,m])=>p==='/chat/1/speech' && m==='POST'));
voices[0].click();
assert.equal(voices[0]['aria-pressed'],'false');
assert(body.text.includes('₹90') && body.text.includes('chat_changed'));
assert.equal(body.all.filter(n=>n.tag==='h3').length,2);
await body.all.find(n=>n.tag==='button' && n.text.includes('undo')).click();
await settles();
assert.deepEqual(undos,[7]);
await get('chat-clear').click();
assert(!paths.some(([,m])=>m==='DELETE'));
window.confirm = ()=>true;
await get('chat-clear').click();
await settles();
assert.equal(paths.filter(([,m])=>m==='DELETE').length,1);
assert(!body.text.includes('<script>'));
globalThis.request = async () => { throw {code:'offline'}; };
await chat.refresh();
assert.equal(get('chat-error').textContent,'err_offline');
assert(!get('chat-retry').hidden);
globalThis.request = async () => ({turns:[{...turn,status:'undone',question:'Tea?',purchase:{price:40}}],next:null});
await get('chat-retry').click();
assert(body.text.includes('undone') && body.text.includes('Tea?'));
window.conversationcleared();
assert(!body.text.includes('Tea?'));
let late;
globalThis.request = () => new Promise(resolve=>{late=resolve;});
const waiting = chat.refresh();
watch(globalThis.now='week');
late({turns:[turn]});
await waiting;
assert(!body.text.includes('<script>'));
report('ok');
