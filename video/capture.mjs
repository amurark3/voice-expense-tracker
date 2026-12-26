// Exercise the real app in a new SQLite database. Only the microphone input is synthetic.
import { DatabaseSync } from 'node:sqlite';
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import { writeFileSync, readFileSync, mkdtempSync, mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { setTimeout as wait } from 'node:timers/promises';
import assert from 'node:assert/strict';

const keyRef = process.env.SARVAM_KEY_REF; // where 1Password keeps the key, not the key itself
if (!keyRef?.startsWith('op://')) throw Error('Set SARVAM_KEY_REF to the op:// reference of the Sarvam key');

const dest = 'video/public/',
  address = 'http://127.0.0.1:8937';
const db = mkdtempSync(tmpdir() + '/bahi-film-') + '/demo.db';
mkdirSync(dest + 'shots', { recursive: true });
const shots = {},
  marks = {},
  taps = {};
if (await fetch(address).catch(() => false)) throw Error('Port 8937 already in use');
const proc = spawn(
  'op',
  [
    'run',
    '--',
    '.venv/bin/python',
    '-m',
    'uvicorn',
    'app.server:app',
    '--port',
    '8937',
    '--host',
    '127.0.0.1',
  ],
  {
    env: {
      ...process.env,
      DATABASE_URL: '',
      EXPENSES_DB: db,
      SUPABASE_URL: '',
      SUPABASE_PUBLISHABLE_KEY: '',
      SECURE_COOKIE: '0',
      SARVAM_API_KEY: keyRef,
    },
    stdio: 'inherit',
    detached: true,
  },
);
let browser,
  running = false;
try {
  for (let i = 0; i < 120; i++) {
    if (proc.exitCode !== null) throw Error('Demo server failed to start');
    if ((await fetch(address).catch(() => null))?.ok) break;
    await wait(500);
  }
  browser = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
  const page = await browser.newPage({
    viewport: { width: 390, height: 820 },
    deviceScaleFactor: 2,
    hasTouch: true,
    isMobile: true,
    colorScheme: 'light',
  });
  page.setDefaultTimeout(15000);
  page.on('pageerror', (err) => console.error(err.message));
  await page.addInitScript(() => {
    // Feed the generated MP3 into the same MediaRecorder used on a real handset.
    navigator.mediaDevices.getUserMedia = async () => {
      const ctx = new AudioContext(),
        src = ctx.createBufferSource(),
        sink = ctx.createMediaStreamDestination();
      src.buffer = await ctx.decodeAudioData(
        Uint8Array.from(atob(window.take), (c) => c.charCodeAt(0)).buffer,
      );
      src.connect(sink);
      src.onended = () => {
        window.finished = true;
      };
      await ctx.resume();
      src.start(ctx.currentTime + 0.24);
      return sink.stream;
    };
  });
  await page.goto(address);
  const tap = async (id, selector) => {
    const target = page.locator(selector).first();
    const { x, y, width, height } = await target.boundingBox();
    taps[id] = [(x + width / 2) / 390, (y + height / 2) / 820];
    await target.tap();
  };
  const shot = async (name) => {
    await wait(420);
    await page.screenshot({ path: dest + name + '.png' });
  };
  const clip = async (name, act) => {
    const start = performance.now(),
      frames = (shots[name] = []);
    const now = () => Math.round(performance.now() - start);
    running = true;
    const record = (async () => {
      let prior;
      while (running) {
        const ms = now(),
          bytes = await page.screenshot({ type: 'jpeg', quality: 93 });
        if (!prior?.equals(bytes)) {
          const file = 'shots/' + name + frames.length + '.jpg';
          writeFileSync(dest + file, bytes);
          frames.push([ms, file]);
          prior = bytes;
        }
        await wait(Math.max(0, 62 - (now() - ms)));
      }
    })();
    await wait(250);
    await act(now);
    await wait(550);
    running = false;
    await record;
    console.log(name, frames.length, now());
  };
  await page.locator('#get-started').tap();
  await page.waitForSelector('#picker-list .language');
  await shot('picker');
  await clip('pick', async () => {
    await page.locator('#picker-list [lang="en-IN"]').tap();
    await tap('pick', '#confirm-language');
    await page.waitForSelector('#book:not([hidden])');
  });
  await shot('empty');
  for (const [name, total] of [
    ['add', 160],
    ['edit', 140],
  ]) {
    await page.evaluate(
      (mp3) => {
        window.take = mp3;
        window.finished = false;
      },
      readFileSync(dest + name + '.mp3', 'base64'),
    );
    await clip(name, async (now) => {
      await tap(name, '#mic');
      await page.waitForSelector('[data-state="listening"]');
      marks[name + 'On'] = now() + 230;
      await page.waitForFunction(() => window.finished);
      await wait(210);
      const result = page.waitForResponse((r) => r.url().endsWith('/api/recordings'), {
        timeout: 60000,
      });
      await tap(name + 'Stop', '#mic');
      marks[name + 'Off'] = now();
      const json = await (await result).json();
      console.log(JSON.stringify(json));
      assert.equal(json.data?.kind, 'saved');
      await page.waitForFunction(
        (t) => document.querySelector('#total').textContent === '₹' + t,
        total,
        { timeout: 9000 },
      );
      marks[name + 'Saved'] = now();
    });
    await shot(name + 'Saved');
    await page.locator('.slip-close').first().tap();
    await shot(name + 'Clean');
  }
  const text = page.waitForResponse((r) => r.url().endsWith('/api/summary'), { timeout: 65000 });
  const audio = page.waitForResponse((r) => r.url().includes('/api/summary/audio'), {
    timeout: 90000,
  });
  await tap('hear', '#hear');
  const summary = (await (await text).json()).data.text;
  console.log(summary);
  const spoken = await audio;
  assert(spoken.ok());
  // Chromium may omit media bodies from its inspector. Use the exact audio the app cached.
  const saved = new DatabaseSync(db, { readOnly: true });
  const row = saved.prepare('SELECT audio FROM spoken WHERE kind=?').get('summary');
  saved.close();
  assert(row.audio.length > 0);
  writeFileSync(dest + 'reply.mp3', row.audio);
  await shot('summary');
  await page.reload();
  await page.waitForSelector('#open-month');
  const api = page.context().request;
  const today = (await (await api.get(address + '/api/week')).json()).data.today;
  const items = [
    ['Rice', 350, 'groceries'],
    ['Metro', 65, 'local_travel'],
    ['Milk', 60, 'milk_dairy'],
    ['Apples', 180, 'vegetables_fruit'],
    ['Lunch', 245, 'eating_out'],
    ['Coffee', 80, 'chai_snacks'],
    ['Bus', 35, 'local_travel'],
  ];
  // Add an illustrative history via the normal form endpoint for the calendar view.
  for (let i = 1; i < Number(today.slice(-2)); i++) {
    if (i % 4 === 0) continue;
    const [item, amount, category] = items[i % items.length];
    const r = await api.post(address + '/api/entries', {
      data: {
        request_id: 'example-' + i,
        item,
        amount,
        category,
        date: today.slice(0, -2) + String(i).padStart(2, '0'),
      },
    });
    assert.equal(r.status(), 200);
  }
  await page.reload();
  await page.waitForSelector('#open-month');
  await tap('month', '#open-month');
  await page.waitForSelector('.day-column');
  await shot('month');
  const labels = JSON.parse(readFileSync('app/static/i18n/en-IN.json'));
  const month = (await (await api.get(address + '/api/month')).json()).data;
  const monthBreakdown = month.categories
    .slice(0, 2)
    .map(({ category, amount }) => [labels['cat_' + category] ?? category, amount]);
  await clip('day', async () => {
    await tap('day', '[data-key="' + today + '"]');
  });
  await shot('day');
  writeFileSync(
    dest + 'capture.json',
    JSON.stringify({ shots, marks, taps, summary, monthBreakdown }, null, 2),
  );
} finally {
  running = false;
  if (browser) await browser.close();
  if (proc.exitCode === null) process.kill(-proc.pid, 'SIGINT');
}
