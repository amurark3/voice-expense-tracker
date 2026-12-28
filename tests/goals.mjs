import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createGoals} from './goals.js';
import {useWords} from './i18n.js';
import {connectViews, view, openWeek} from './views.js';

const nodes = {};
class Node {
  constructor(tag) {
    Object.assign(this,{tag, on:{}, dataset:{}, children:[], value:'', classList:{toggle(){}},
      style:{setProperty(k,v){this[k]=v}}, content:{firstElementChild:{cloneNode:()=>new Node('svg')}}});
  }
  setAttribute(k,v){this[k]=v; if(k==='id') nodes[v]=this}
  removeAttribute(k){delete this[k]}
  append(...items){this.children.push(...items)}
  replaceChildren(...items){this.children=items}
  remove(){}
  scrollIntoView(){}
  focus(){document.activeElement=this}
  addEventListener(k,f){this.on[k]=f}
  click(){this.on.click?.({currentTarget:this,preventDefault(){}})}
  showModal(){this.open=true}
  close(){this.open=false;this.on.close?.()}
  get all(){return [this,...this.children.flatMap(n=>n instanceof Node?n.all:[])]}
  get text(){return this.children.map(n=>n instanceof Node?n.text:n).join('')+(this.textContent||'')}
  contains(n){return this.all.includes(n)}
  querySelector(k){return this.all.find(n=>n.tag===k)??new Node(k)}
  querySelectorAll(k){return this.all.filter(n=>n.tag===k)}
}
const get=id=>nodes[id]??=new Node(id);
globalThis.document={getElementById:get,createElement:k=>new Node(k),documentElement:{},querySelectorAll:()=>[],querySelector:()=>null};
globalThis.history={state:null,replaceState(s){this.state=s},pushState(s){this.state=s},back(){window.popstate({state:this.state=null})}};
globalThis.window={history,addEventListener(k,f){this[k]=f},scrollTo(){},scrollY:0};
useWords('en-IN', JSON.parse(readFileSync(new URL('words.json',import.meta.url))));
const wait=()=>new Promise(setImmediate);
const week={today:'2026-12-26',entries:[{item:'Tea',amount:40,date:'2026-12-26',category:'chai_snacks'}],
  total:40,categories:[{category:'chai_snacks',amount:40}]};
const data={goals:[],reached:[],first:null,tip:null};
const goa={id:3,name:'Goa <img>',target:50000,saved:18500,left:31500,by:'2027-03-31',ready_on:'2027-03-31',
  rate_day:332,needs_month:10500,state:'on_track',text:'On time for 31 March.'};
let moves=[{id:1,day:week.today,amount:500,batch_id:4}],writes=[],fail=false,undone;
globalThis.request=async (path,opt)=>{
  if(!opt || opt.method==='GET') return {...data.goals.concat(data.reached).find(g=>path==='/goals/'+g.id),moves};
  writes.push([path,opt.method,opt.json]);
  if(fail) throw {code:'offline'};
  if(path.endsWith('/moves')){
    const n=opt.json.amount*(opt.json.kind==='put'?1:-1);
    goa.saved+=n; goa.left-=n;
    moves.push({id:2,day:'2026-12-01',amount:n,batch_id:5});
    if(goa.left<=0){goa.state='reached';data.goals=[];data.reached=[goa];data.first=null}
    else if(n>0) goa.ready_on='2027-03-29';
  }
  return {batch_id:5,changes:[]};
};
globalThis.undo=async id=>{undone=id;if(fail)throw {code:'undo_conflict'}};
let price=false,habit=false;
const goals=createGoals({refresh:async()=>{goals.draw(week);return true},saved(){},buy:()=>price=true,habit:at=>habit=at,showPicker(){}});
connectViews(); goals.draw(week);
assert.equal(view(),'week');assert(get('menu-goals').hidden);
week.goals=data;goals.draw(week);
const page=get('goals'),sheet=get('named-sheet'),content=get('named-content');
const click=async id=>{get(id).click();await wait()};
const type=(k,v)=>{get('named-'+k).value=v;get('named-form').on.input?.()};
const submit=async()=>{get('named-form').on.submit({preventDefault(){}});await wait()};
assert.equal(view(),'goals');assert.match(page.text,/saving for/);
for(const name of ['trip','phone','festival','emergency']){
  await click('start-'+name);assert(get('named-name').value);sheet.close();
}
await click('goals-new');await submit();assert.equal(writes.length,0);
type('name','Goa <img>');type('target','50,000');type('by','2027-03-31');type('saved','18500');
assert.match(content.text,/₹/);fail=true;await submit();assert(sheet.open);
fail=false;await Promise.all([submit(),submit()]);
assert.equal(writes.length,2);assert.equal(writes[0][2].request_id,writes[1][2].request_id);
assert.equal(writes[1][2].saved,18500);assert.equal(writes[1][2].name,goa.name);
data.goals=[{...goa,id:7,name:'Phone',by:null},goa];data.first=3;data.tip={text:'Three fewer'};goals.draw(week);
assert(page.text.indexOf('Goa <img>')<page.text.indexOf('Phone'));
assert.match(page.text,/₹37,000 saved/);assert.match(page.text,/for 2 things that add up to ₹1,00,000/);assert.match(page.text,/95 days left/);
assert(!page.text.includes('Spent today'));assert(page.contains(get('goals-new')));
assert.equal(page.all.filter(n=>/goal-card sun/.test(n.class)).length,1);
assert(!page.all.some(n=>n.tag==='img'));
await click('goals-buy');assert(price);
// The first goal also tells which habit shortens its way. Its own page draws that way. Without true figures neither.
const best={id:'f',kind:'often',saves:1500,name:'Swiggy',title:'Swiggy, 10 times',text:'Skip 5.'};
const way={from:week.today,to:'2027-03-31',target:50000,now:[18500,32000],with:[18500,36800],gain:4800};
week.habits={goal:{id:3},findings:[best],path:way};goals.draw(week);goals.open();
assert.match(page.text,/With the saving on Swiggy: 12 days sooner/);assert.equal(page.text.split('With the saving on').length,2);
await click('goal-habit');assert.equal(habit,0);await click('pot-3');
for(const word of ['Will it be ready in time?','At this pace₹32,000','With this change₹36,800','What would help','Swiggy12 days sooner','About ₹1,500 a month'])assert(page.text.includes(word),word);
await click('goal-help-0');assert.equal(habit,0);
assert.match(page.text,/Needs about ₹10,000 a month/);
// Without a known pace: what it takes, and what the habit alone would bring. Without a date: when that would be enough.
week.habits={...week.habits,findings:[{...best,name:'Swiggy'}],path:null};goals.draw(week);await wait();assert(!page.text.includes('At this pace'));
assert.match(page.text,/With the saving on Swiggy₹23,250/);await click('goals-back');await click('pot-7');assert(!page.text.includes('What would help'));goals.open();
await click('pot-3');week.habits={...week.habits,findings:[]};goals.draw(week);await wait();assert(!page.text.includes('Swiggy'));assert.match(page.text,/Needs about/);goals.open();
assert.match(page.text,/₹31,500 to go/);
assert.equal(get('edit-7')['aria-label'],'Edit: Phone');assert.equal(get('delete-7')['aria-label'],'Delete: Phone');
await click('delete-7');assert(sheet.open);assert.match(content.text,/Delete this goal/);sheet.close();
await click('edit-7');assert.equal(get('named-name').value,'Phone');sheet.close();
await click('put-7');assert(sheet.open);sheet.close();await click('pot-7');goals.open();
delete week.habits;goals.draw(week);
await click('pot-7');await click('goals-first');assert.equal(writes.at(-1)[0],'/goals/7/first');
goals.open();await click('pot-3');assert.match(page.text,/95 days left/);
// Edit and Delete stand in the top beside the name, and nowhere else.
const top=page.all.find(n=>n.tag==='header');
for(const id of ['goals-edit','goals-remove'])assert(top.contains(get(id)));
assert.equal(page.text.split('Edit').length,2);assert.equal(page.text.split('Delete').length,2);
await click('goals-edit');type('name','Goa & family');type('by','');await submit();
assert.equal(writes.at(-1)[1],'PATCH');assert.equal(writes.at(-1)[2].by,null);
await click('goals-take');type('amount','19000');await submit();assert.equal(writes.length,4);
type('amount','300');await submit();assert.equal(writes.at(-1)[2].kind,'take');
sheet.close();await click('goals-put');await click('quick-500');assert.equal(writes.length,5);
await submit();assert.match(content.text,/2 days sooner/);sheet.close();
fail=true;await click('undo-1');assert.equal(undone,4);assert.match(page.text,/undone/);fail=false;
await click('undo-1');await click('goals-remove');assert.match(content.text,/18,700/);sheet.close();
await click('goals-remove');await click('named-confirm');assert.match(writes.at(-1)[0],/^\/goals\/3\?request_id=/);
data.goals=[goa];goals.draw(week);goals.open();await click('pot-3');await click('goals-put');
type('amount','31300');await submit();assert.match(content.text,/50,000/);assert.match(content.text,/26 days/);
await click('named-next');assert(get('named-name'));sheet.close();
openWeek();assert.equal(view(),'week');goals.open();assert.equal(view(),'goals');
goals.draw({...week,goals:null});assert.equal(view(),'week');
// A voice response can only explain a change. It must never repeat the write.
data.goals=[{...goa,id:44,state:'new',saved:0,left:50000}];data.reached=[];data.first=44;
goals.draw(week);
const turn={kind:'saved',changes:[],transcript:'Save for Goa'};
const total=writes.length;
await goals.voice(turn,{goals:[],reached:[]});
assert(sheet.open && content.text.includes('already'));
await click('named-edit');assert.equal(get('named-name').value,goa.name);sheet.close();
await goals.voice(turn,{goals:[],reached:[]});
await click('named-put');assert.equal(get('named-amount').value,'');sheet.close();
await goals.voice(turn,{goals:[{...data.goals[0],saved:100}],reached:[]});
assert(sheet.open);await click('named-done');assert(!sheet.open);
await goals.voice({...turn,changes:[{}]},{goals:[],reached:[]});assert(!sheet.open);
assert.equal(writes.length,total);
const original=request;
globalThis.request=async()=>{throw {code:'offline'}};
await click('pot-44');assert.match(page.text,/Try again/i);
globalThis.request=original;await click('pot-retry');assert.match(page.text,/50,000/);
goals.open();
let finish;
globalThis.request=()=>new Promise(resolve=>finish=resolve);
await click('pot-44');goals.open();finish({...data.goals[0],moves:[]});await wait();
assert(page.text.includes('Add a goal'));
globalThis.request=original;
// Don't turn a misplaced comma or a second sum into a different amount.
await click('goals-new');type('name','trip');
for(const amount of ['3,5','50 30','1.999','100 ₹ 500']){
  type('target',amount);await submit();assert.equal(writes.length,total);
}
type('target','१,२०,०००');await submit();
assert.equal(writes.at(-1)[2].target,120000);
assert(!('by' in writes.at(-1)[2])&&!('saved' in writes.at(-1)[2]));
