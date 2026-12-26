// Use the repo's normal SQLite store and a fixed date for a reproducible month.
// Sarvam is stubbed here. This walkthrough uses only the manual-entry and chart APIs.
import {chromium} from 'playwright';
import {spawn} from 'node:child_process';
import {mkdirSync,writeFileSync} from 'node:fs';
import {setTimeout as pause} from 'node:timers/promises';
import assert from 'node:assert/strict';
const out='video/public/launch/';
mkdirSync(out,{recursive:true});
const server=spawn('.venv/bin/python',['-c',`
import tempfile, uvicorn, socket, datetime
from app import guard
from app.config import Settings
from app.store import Store
from app.main import create_app
from tests.fakes import FakeSarvam
from app.rules import INDIA
guard.arrival=lambda:datetime.datetime(2026,12,26,15,0,tzinfo=INDIA)
with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
    sock.bind(("127.0.0.1",0))
    app=create_app(Settings(secure_cookie=False),Store(folder+"/film.db"),FakeSarvam())
    print(sock.getsockname()[1],flush=True)
    uvicorn.Server(uvicorn.Config(app,log_level="warning")).run(sockets=[sock])
`],{stdio:['ignore','pipe','inherit']});
let browser;
try{
  const port=await new Promise((res,rej)=>{server.stdout.once('data',v=>res(Number(v)));server.once('exit',()=>rej(Error('server startup failed')))});
  const origin='http://127.0.0.1:'+port;
  browser=await chromium.launch();
  const pg=await browser.newPage({viewport:{width:390,height:810},deviceScaleFactor:2,hasTouch:true,isMobile:true,colorScheme:'light'});
  pg.setDefaultTimeout(6500);
  const api=pg.context().request;
  const answer=async req=>{const r=await req;const body=await r.json();assert(body.success,JSON.stringify(body.error));return body.data;};
  await answer(api.put(origin+'/api/settings',{data:{language:'en-IN'}}));
  const entries=[1,3,6,8,11,14,16,20,22,24].map(day=>[day,'Chai',40,'chai_snacks']);
  for(const day of [2,9,17,23])entries.push([day,'Rice',75,'groceries']);
  for(const day of [5,13,21])entries.push([day,'Metro',60,'local_travel']);
  entries.push([24,'Auto',120,'local_travel']);
  for(const [i,[day,item,amount,category]] of entries.entries()){
    await answer(api.post(origin+'/api/entries',{data:{date:'2026-12-'+String(day).padStart(2,'0'),request_id:'film'+i,item,amount,category}}));
  }
  const m=await answer(api.get(origin+'/api/month'));
  assert.equal(m.total,1000);
  assert.equal(m.categories[0].amount,400);
  assert.equal(Math.max(...m.days.map(d=>d.amount)),160);
  const taps={};
  const pic=async label=>{await pause(490);await pg.screenshot({path:out+label+'.png'})};
  const tap=async(label,sel)=>{
    const el=pg.locator(sel).first();
    const b=await el.boundingBox();assert(b);
    taps[label]=[b.x+b.width/2,b.y+b.height/2];
    await el.tap();
  };
  await pg.goto(origin);
  await pg.waitForSelector('#menu-month');
  await pic('week');
  await tap('month','#menu-month');
  await pg.waitForSelector('.day-column');
  await pic('month');
  await tap('chai','[data-key="category chai_snacks"]');
  await pg.waitForSelector('#month-list .filter');
  await pause(500);
  assert.equal(await pg.locator('#month-list .entry').count(),10);
  await pic('chai');
  await tap('clear','#month-list [data-key="clear"]');
  await pg.evaluate(()=>window.scrollTo({top:0,behavior:'instant'}));
  await pic('clear');
  await tap('day','[data-key="2026-12-24"]');
  await pg.waitForSelector('#month-day .entry');
  assert.equal(await pg.locator('#month-day .entry').count(),2);
  await pic('day');
  console.log(taps,await pg.locator('#month-day').innerText());
  writeFileSync(out+'taps.json',JSON.stringify(taps));
  await pg.setViewportSize({width:1220,height:762});
  await pg.goto(origin);
  await pg.waitForSelector('.day-column');
  await pic('desktop');
}finally{
  if(browser)await browser.close();
  if(server.exitCode===null)server.kill('SIGTERM');
}
