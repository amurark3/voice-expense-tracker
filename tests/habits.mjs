import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { book, empty, attempt, finding } from './habit_book.mjs';
import { createHabits } from '../app/static/habits.js';
import { createGoals } from '../app/static/goals.js';
import { useWords } from '../app/static/i18n.js';
import { connectViews, view, openWeek, goHome } from '../app/static/views.js';


const nodes = {};
class Element {
  constructor(tag) {
    Object.assign(this, {tag, children:[], on:{}, dataset:{}, style:{setProperty(k,v){this[k]=v}},
      content:{firstElementChild:{cloneNode:()=>new Element('svg')}}, classList:{toggle(){}}});
  }
  setAttribute(k,v){this[k]=v;if(k==='id')nodes[v]=this}
  removeAttribute(k){delete this[k]}
  append(...items){this.children.push(...items)}
  replaceChildren(...items){this.children=items}
  remove(){}
  focus(){document.activeElement=this}
  scrollIntoView(){}
  addEventListener(k,f){this.on[k]=f}
  closest(){return null}
  click(){this.on.click?.({currentTarget:this})}
  close(){this.open=false}
  showModal(){this.open=true}
  get all(){return [this,...this.children.flatMap(n=>n instanceof Element?n.all:[])]}
  get text(){return this.children.map(n=>n instanceof Element?n.text:n).join('')+(this.textContent||'')}
  contains(n){return this.all.includes(n)}
  querySelector(k){return this.all.find(n=>n.tag===k)??new Element(k)}
  querySelectorAll(k){return this.all.filter(n=>n.tag===k)}
}
const get=id=>nodes[id]??=new Element(id);
globalThis.document={getElementById:get,createElement:k=>new Element(k),documentElement:{},
  querySelectorAll:()=>[],querySelector:()=>null};
globalThis.history={state:null,replaceState(s){this.state=s},pushState(s){this.state=s},back(){window.popstate({state:this.state=null})}};
globalThis.window={history,addEventListener(k,f){this[k]=f},scrollTo(){},scrollY:0};
const locale=code=>useWords(code,JSON.parse(readFileSync(new URL('../app/static/i18n/'+code+'.json',import.meta.url))));
locale('en-IN');
window.matchMedia=()=>({matches:false});
globalThis.Audio=class {addEventListener(){}};
const {drawTurns}=await import('../app/static/chatpage.js');
const {changeSlip,questionSlip}=await import('../app/static/slips.js');
const calls=[], saved=[], asked=[];
let noticed=null;
let data=empty, fail=false, actual, opened, refreshed=true;
const goals=createGoals({refresh, saved:r=>saved.push(r)});
const habits=createHabits({refresh, saved:r=>saved.push(r),goals,showPicker(){},buy:()=>opened='buy',month:day=>opened=day});
const page=get('habits'), has=id=>page.contains(get(id)), tick=()=>new Promise(setImmediate);
const click=async id=>{assert(has('habit-'+id),id);get('habit-'+id).click();await tick()};
function draw(next, reached=[]) {
  data=next;
  const week={habits:data,entries:[],categories:[],today:'2026-12-26',goals:{first:1,goals:[],reached}};
  goals.draw(week);habits.draw(week);
}
async function refresh(){if(refreshed)draw(data);return refreshed}
globalThis.fetch=async(path,{method,body})=>{
  const json=body&&JSON.parse(body);
  calls.push([path,method,json]);
  if(path.includes('/habits/insights')){calls.pop();asked.push(path);if(!noticed)throw Error();return {ok:true,headers:{get(){}},json:async()=>({success:true,data:noticed})}}
  if(fail)throw Error();
  let result={};
  if(method==='GET')result=path.includes('example')?{...book,example:true}:actual??data;
  if(method==='POST'&&path.endsWith('/tries'))data={...data,try:attempt};
  if(method==='PATCH'&&path.includes('tries'))data={...data,try:{...attempt,...json,state:json.answer??'running'}};
  if(method==='DELETE')data={...data,try:{...attempt,state:'stopped'}};
  if(method==='PATCH'&&path.endsWith('habits'))data={...data,...json,nudge:null};
  if(path.endsWith('/put'))result={batch_id:90,changes:[]};
  return {ok:true,headers:{get(){}},json:async()=>({success:true,data:result})};
};
connectViews();draw(empty);
assert.equal(view(),'habits');assert.match(page.text,/5/);assert.match(page.text,/8/);
get('open-statement').on.click=()=>opened='statement';
await click('statement');assert.equal(opened,'statement');
assert.match(page.text,/5 more days/);assert.match(page.text,/weeks of expenses at once/);
draw({...empty,expenses:0,missing:{days:14,expenses:10}});assert.match(page.text,/two weeks/);
assert(!page.text.includes('14'));
await click('example');assert.match(page.text,/Example/);
await click('try');assert.match(page.text,/your own book/);assert.match(page.text,/₹2,150/);
await click('finding-0');assert.match(page.text,/Example/);await click('start');assert.match(page.text,/your own book/);
assert(get('dock').hidden);assert.equal(calls.length,1);
assert.equal(calls[0][0],'/api/habits/example?language=en-IN');
const sampleStep=history.state;
await click('exit');assert(!get('dock').hidden);assert(has('habit-statement'));
await click('goal');assert.equal(view(),'goals');openWeek();assert.equal(view(),'week');goHome();
draw(book);
for(const word of ['₹420','₹980','₹1,880','Saturday','Goa trip','20%','₹800'])assert(page.text.includes(word),word);
// Once in the words of the habit, once as a choice, and once in the sum of what is picked.
assert.equal(page.text.split('₹1,320').length,4);
draw({...book,findings:book.findings.slice(0,2)});assert(!has('habit-all'));
draw(book);assert(has('habit-all'));
await click('all');assert.match(page.text,/Fewer rides/);
await click('finding-3');assert(!has('habit-start'));goHome();
await click('finding-1');assert.match(page.text,/₹47,900/);assert.match(page.text,/Try keeping Saturday/);assert(!has('habit-limit'));goHome();
await click('try');assert.match(page.text,/₹50,000/);assert.match(page.text,/₹46,200/);
assert.equal(String(get('habit-limit').value),'1');
get('habit-limit').value='2';await click('start');assert.equal(calls.length,1);
get('habit-limit').value='0';fail=true;await click('start');fail=false;
const first=calls.at(-1);assert(first[2].request_id);
await Promise.all([click('start'),click('start')]);assert.deepEqual(calls.at(-1),first);
assert.equal(calls.length,3);assert.equal(first[0],'/api/habits/tries');
assert.deepEqual(first[2],{finding:finding.id,limit:0,request_id:first[2].request_id});
assert.match(page.text,/One Swiggy/);assert(!has('habit-put'));
assert.equal(document.activeElement.id,'habit-heading');
get('habit-limit').value='0';await click('change');
assert.deepEqual(calls.at(-1),['/api/habits/tries/12','PATCH',{limit:0}]);
await click('stop');assert.deepEqual(calls.at(-1),['/api/habits/tries/12','DELETE',undefined]);
draw({...book,try:{...attempt,state:'unsure'}});
assert(!has('habit-put'));await click('missed');assert.deepEqual(calls.at(-1)[2],{answer:'missed'});
assert(!has('habit-put'));
draw({...book,try:{...attempt,state:'unsure'}});await click('kept');
assert.deepEqual(calls.at(-1)[2],{answer:'kept'});assert.match(page.text,/Put ₹310 in Goa trip/);
actual={...data,goal:{...book.goal,id:9}};
await click('put');assert.equal(saved.length,0);actual=null;
refreshed=false;await click('put');assert.equal(saved[0].batch_id,90);assert.match(saved[0].answer,/310 rupees going into Goa trip/);refreshed=true;
assert.equal(calls.at(-1)[0],'/api/habits/tries/12/put');assert(calls.at(-1)[2].request_id);
assert(!has('habit-put'));
draw({...data,goal:null,try:{...data.try,id:17}});assert(has('habit-goal'));assert(!has('habit-put'));
draw({...book,findings:[],could_free:0});assert(!has('habit-try'));assert(!has('habit-swap-0'));
draw({...book,goal:{...book.goal,fixed:false,sooner:3}});assert.match(page.text,/3 days sooner/);
const usual=globalThis.fetch;
globalThis.fetch=async()=>({ok:false,status:429,headers:{get(){}},json:async()=>({success:false,data:null,error:{code:'limit'}})});
draw({...book,try:attempt});await click('stop');assert.match(page.text,/limit for today/);globalThis.fetch=usual;
const nudge={id:'n/1',kind:'day',try:false,text:'Saturday <img>'};
draw({...book,nudge});assert.match(page.text,/Saturday <img>/);assert(!page.querySelectorAll('img').length);
assert.equal(calls.at(-1)[0],'/api/habits/nudges/n%2F1/seen');
await click('mute');assert.deepEqual(calls.at(-1),['/api/habits','PATCH',{nudges:false}]);
await click('remind');assert.deepEqual(calls.at(-1)[2],{nudges:true});
const slip=changeSlip({changes:[],nudge},{byHand:true});
assert.equal(slip.nudge,nudge);assert.equal(questionSlip('?',null,[],null,slip).nudge,nudge);
const chat=get('chat');
drawTurns(chat,[{id:1,day:'2026-12-26',changes:[],habit:finding,try:attempt}], '2026-12-26', {});
assert.match(chat.text,/₹610/);assert.match(chat.text,/One Swiggy/);
drawTurns(chat,[{id:1,day:'2026-12-26',changes:[],answer:finding.title+'. '+finding.text,habit:finding}], '2026-12-26', {});
assert.equal(chat.text.split(finding.title).length,2);
for(const lang of ['en-IN','hi-IN','bn-IN','mr-IN','gu-IN','kn-IN','te-IN','pa-IN','ta-IN','ml-IN','od-IN','hi-Latn-IN']){
  locale(lang);draw(book);await click('finding-0');assert(!page.text.includes('hpage_'));goHome();
}

locale('en-IN');
draw(empty);
window.popstate({state:sampleStep});await tick();
assert.match(page.text,/Example/);assert(has('habit-start'));goHome();
await click('example');await click('all');assert(!has('habit-try'));
await click('back');assert(has('habit-exit'));goHome();
draw({...book,try:{...attempt,state:'kept',saved:0}});
assert(!has('habit-put'));await click('later');
await click('buy');assert.equal(opened,'buy');goHome();
draw({...book,try:attempt});
await click('overview');assert(!has('habit-try'));await click('back');
assert(has('habit-stop'));
draw(book);await click('finding-2');await click('start');
assert.equal(calls.at(-1)[2].finding,'small');assert(!('limit' in calls.at(-1)[2]));
draw({...book,nudge});fail=true;await click('mute');assert.match(page.text,/Try again/);
fail=false;await click('mute');
const {nudge:showNudge}=await import('../app/static/habit_nudge.js');
assert.equal(showNudge(nudge,'hidden'),null);
await click('remind');
const after=showNudge({...nudge,id:'after'},'after');
assert.match(after.text,/Don’t remind me/);
const count=calls.length;
showNudge({...nudge,id:'after'},'after');
assert.equal(calls.length,count);
goHome();
const own={...book,goal:null,path:null,ask_goal:true,emergency:6000};
draw(own,[{id:99}]);assert.match(page.text,/You reached your goal! What’s next/);
draw(own);assert.match(page.text,/What would you like it for/);
await click('emergency');assert.equal(get('named-target').value,'6,000');
assert(get('named-content').contains(get('named-by')));assert.equal(get('named-monthly').value,'1,320');assert.match(get('named-content').text,/rounded up/);
get('named-target').value='7000';
get('named-form').on.submit({preventDefault(){}});await tick();
assert.equal(calls.at(-1)[0],'/api/goals');assert.equal(calls.at(-1)[2].monthly,1320);
assert.equal(calls.at(-1)[2].target,7000);
await click('other');assert.equal(get('named-name').value,'');get('named-sheet').close();
await click('trip');assert.equal(get('named-name').value,'A trip');get('named-sheet').close();
await click('dismiss');assert.deepEqual(calls.at(-1)[2],{ask_goal:false});assert(!has('habit-trip'));
const kept={...own,try:{...attempt,state:'kept',id:98},done:{...book.done,kept_amount:1120}};
draw(kept);assert.match(page.text,/Kept so far ₹1,120/);await click('phone');
assert.equal(get('named-name').value,'New phone');assert.match(get('named-content').text,/₹310/);
get('named-target').value='20000';get('named-form').on.submit({preventDefault(){}});await tick();
assert.equal(calls.at(-1)[0],'/api/habits/tries/98/put');
assert.equal(calls.at(-1)[2].expected_saved,310);assert.equal(calls.at(-1)[2].icon,'phone');
assert.equal(saved.at(-1).batch_id,90);
draw({...book,try:{...attempt,state:'kept',put:true}});assert(!has('habit-put'));
habits.draw({});
assert.equal(page.text,'');
// The days before a habit can be found show the person's own money, not only what is missing.
locale('en-IN');
const early={...empty,where:[{category:'chai_snacks',amount:160,keep:0},{category:'eating_out',amount:320,keep:0}],
  so_far:'chai · 4 times, ₹160 in all'};
draw(early);
for(const word of ['Where it went','₹320','chai · 4 times','What are you saving for'])assert(page.text.includes(word),word);
assert(has('habit-statement'));
await click('week');assert.equal(view(),'week');goHome();
draw({...empty,expenses:0,missing:{days:14,expenses:10}});assert.match(page.text,/Or just tell me/);assert(!has('habit-week'));
// An ended try owns the first page only until it is told, or while something waits.
const over={...attempt,id:40,to:'2026-12-25',state:'missed',saved:0,title:'Swiggy · planned up to 1, bought 3',text:'Try one fewer?'};
draw({...book,try:over,nudge:{id:'end1',kind:'end',try:true,text:'Your week is up. Try one fewer?'}});
assert.equal(page.text.split('Try one fewer?').length,2);assert(!page.text.includes('Purchases so far'));
await click('again');assert(has('habit-start'));goHome();
draw({...book,try:{...over,to:'2026-12-24'}});
assert(has('habit-try'));assert.match(page.text,/Tries that worked3 \/ 4/);assert(!has('habit-back'));
const waiting={...over,id:41,to:'2026-12-20',state:'kept',saved:310};
draw({...book,try:waiting});assert(has('habit-put'));
draw({...book,try:{...waiting,put:true}});assert(has('habit-try'));
draw({...book,try:{...waiting,to:'2026-12-10'}});assert(has('habit-try'));assert(!has('habit-put'));
await click('back');assert(has('habit-put'));goHome();
draw({...book,try:{...waiting,to:'2026-12-10',state:'unsure'}});assert(has('habit-try'));
await click('back');assert(has('habit-kept'));goHome();
draw({...book,try:{...waiting,state:'stopped',text:'You’ve stopped'}});assert(!page.text.includes('You’ve stopped'));
// A change that moves nothing by the day has no picture of getting closer.
draw({...book,path:{...book.path,gain:0,with:book.path.now},findings:[{...finding,path_gain:0}]});
await click('finding-0');assert(!page.text.includes('closer to'));goHome();
// An old book is still there, also when nothing was added for months.
data={...empty,expenses:0,missing:{days:14,expenses:10}};
habits.draw({habits:data,today:'2026-12-26',last_expense:'2026-07-12',goals:{goals:[],reached:[]}});
assert.match(page.text,/See that month/);await click('last');assert.equal(opened,'2026-07-12');
// Another tab began a try meanwhile: show that one, not an error.
draw(book);await click('try');
const answers=globalThis.fetch;
globalThis.fetch=async(path,options)=>path.endsWith('/tries')?(data={...data,try:attempt},{ok:false,status:422,headers:{get(){}},json:async()=>({success:false,data:null,error:{code:'invalid'}})}):answers(path,options);
await click('start');await tick();assert(has('habit-stop'));assert(!page.text.includes('didn\'t work'));
globalThis.fetch=answers;
// Praise says what went well. Money that was put away is shown where it went.
draw({...book,findings:[finding,book.findings[4]]});assert.match(page.text,/Fewer rides · ₹300 less/);
draw({...book,try:{...waiting,to:'2026-12-25',put:true}});assert.match(page.text,/Goa trip\u00a0›₹18,500 of ₹50,000/);
// Never a bare name under the total.
draw({...book,goal:{...book.goal,percent:null,beyond:{name:'Vietnam',amount:1160}}});
assert.match(page.text,/Covers all that Goa trip needs each month · about ₹1,160 left for Vietnam/);
draw({...book,goal:{...book.goal,percent:null,beyond:{}}});assert.match(page.text,/Covers all that Goa trip needs each month/);
draw({...book,goal:{...book.goal,percent:null}});assert.match(page.text,/You’re saving for Goa trip/);
// The rent has no bar beside what can be kept.
assert.equal(page.all.filter(n=>n.class==='habit-whole').length,1);assert.match(page.text,/Auto, bus and cab₹1,900Left alone/);
// What stops a try stands at its top.
draw({...book,try:attempt});assert(page.all.find(n=>n.tag==='header').contains(get('habit-stop')));

// The choices add up, and the goal follows them.
const button=label=>page.all.find(n=>n.tag==='button'&&n.text.includes(label));
const list=[{id:1,name:'Goa trip',target:50000,saved:18500,left:31500,by:'2027-03-31',rate_day:332}];
const own2=next=>{data=next;const week={habits:next,entries:[],categories:[],today:'2026-12-26',goals:{first:1,goals:list,reached:[]}};goals.draw(week);habits.draw(week)};
own2(book);assert.equal(button('Swiggy · ₹1,320')['aria-pressed'],'true');
assert.match(page.text,/With the changes you picked: 11 days sooner/);
await click('swap-1');assert.match(page.text,/About ₹1,880 a month/);assert.match(page.text,/picked: 15 days sooner/);
await click('swap-0');await click('swap-1');assert.equal(button('Swiggy · ₹1,320')['aria-pressed'],'false');assert(!page.text.includes('days sooner'));
await click('swap-0');
// Every day can be picked, with a finger or with the arrow keys. The line below tells what is known about it.
assert.match(page.text,/Saturday, 19 December₹800/);assert.equal(page.all.filter(n=>n.class==='habit-cell'&&n.tabindex==='0').length,1);
get('habit-day-20').on.keydown({key:'ArrowDown',preventDefault(){}});assert.equal(document.activeElement.id,'habit-day-27');
assert.match(page.text,/Saturday, 26 December₹600/);
own2({...book,days_detail:[{date:'2026-12-26',total:600,top:[{item:'Shoes',amount:560},{item:'Tea',amount:40}]}]});
assert.match(page.text,/26 DecemberShoes ₹560, Tea ₹40₹600/);
// What the AI noticed comes later, and its own choices with it. It can be tried only where a habit stands behind it.
assert(!page.text.includes('Noticed by AI'));
noticed={ready:true,insights:[{id:'i1',finding:finding.id,title:'Uber <b>',fact:'On 5 days.',action:'Eat first.',saves:1100,days:['2026-12-16','2026-12-04','2026-11-30']},{id:'x',finding:null,title:'Two subscriptions',fact:'₹649 and ₹299.',action:'Keep one.',saves:470,days:[]}],
  swaps:[{id:'s',label:'One Swiggy fewer',saves:900}]};
own2({...book,expenses:65});await tick();await tick();
assert.match(page.text,/Noticed by AI, checked in your bookUber <b>On 5 days. Eat first.30 November, 4, 16 DecemberAbout ₹1,100 a month/);assert(!page.querySelectorAll('b').some(n=>n.text));
assert(button('Swiggy · ₹1,320'),'a choice they made stays');
const before=asked.length;own2({...book,expenses:65});await tick();assert.equal(asked.length,before,'the same book is asked about once');
assert(!has('habit-insight-1'));
await click('insight-0');assert(has('habit-start'));goHome();
// Without an answer the page stays as it was.
noticed=null;own2({...book,expenses:66});await tick();await tick();assert(!page.text.includes('Noticed by AI'));assert(!has('habit-error'));
// The choices can be there before there is anything to notice.
noticed={ready:false,insights:[],swaps:[{id:'s',label:'One Swiggy fewer',saves:900}]};goHome();draw(empty);own2({...book,expenses:67});await tick();await tick();
// The example asks for its own, and offers nothing that would need a real book.
noticed={ready:true,insights:[{id:'x',finding:null,title:'Two subscriptions',fact:'a',action:'b',saves:470,days:[]}],swaps:[{id:'s',label:'One Swiggy fewer',saves:900}]};
draw(empty);await click('example');await tick();await tick();assert.match(asked.at(-1),/insights\?example=1&language=en-IN/);
assert.match(page.text,/Two subscriptions/);assert(!has('habit-insight-0'));await click('put-in');assert.match(page.text,/your own book/);
