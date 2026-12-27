// Drives the real page against a local server with a fake Sarvam (see tests/fakes.py), from the outside:
// node tests/pay_browser.mjs http://127.0.0.1:8300 [folder for pictures]
// Playwright is not a dependency of the app, so its place is given in PLAYWRIGHT.
import assert from 'node:assert/strict';

const { chromium } = await import(process.env.PLAYWRIGHT ?? 'playwright');
const [, , base, pictures] = process.argv;
const today = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });
const [year, month, day] = today.split('-');
const short = `${day}-${month}-${year.slice(2)}`;
const FIRST = `Rs 250.00 debited from A/c XX1234 on ${short} to CHAAYOS via UPI`;
const link = (...messages) => '/#pay=' + encodeURIComponent(messages.join('\n---\n'));
const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] });

async function visitor(language, size = { width: 390, height: 844 }, more = {}) {
  const context = await browser.newContext({ viewport: size, permissions: ['clipboard-write'], ...more });
  const page = await context.newPage();
  page.setDefaultTimeout(9000);
  const sent = [];
  page.on('request', request => sent.push(request.method() + ' ' + request.url() + ' ' + (request.postData() ?? '')));
  page.on('pageerror', error => { throw error; });
  page.on('console', message => { if (message.type() === 'error' && !/404|415|422/.test(message.text())) throw new Error(message.text()); });
  if (language) {
    await page.goto(base);
    await call(page, '/settings', { language }, 'PUT');
    await page.reload();
    await page.waitForSelector('#book:not([hidden])');
  }
  return { page, sent };
}

const call = (page, path, json, method = 'POST') => page.evaluate(async ([path, json, method]) => {
  const reply = await fetch('/api' + path, { method, headers: { 'Content-Type': 'application/json' }, body: json && JSON.stringify(json) });
  return (await reply.json()).data;
}, [path, json, method]);
const entries = async page => (await call(page, '/pay/book', undefined, 'GET')).entries;
const title = page => page.locator('#pay-title').innerText();
const open = page => page.waitForSelector('#pay-sheet[open]');
const closed = page => page.waitForFunction(() => !document.getElementById('pay-sheet').open);
const wait = page => page.waitForTimeout(600);
const again = async (page, ...messages) => {
  await page.evaluate(hash => { location.hash = hash; }, link(...messages).slice(1));
  await page.waitForFunction(() => location.hash === '');
};
async function picture(page, name) {
  if (!pictures) return;
  await page.waitForTimeout(350);
  await page.screenshot({ path: `${pictures}/${name}.png` });
}

const checks = {
  async 'the first message, one tap, never twice'() {
    const { page, sent } = await visitor('en-IN');
    await page.goto(base + link(FIRST));
    await open(page);
    assert.equal(await title(page), '₹250 to Chaayos. Add it?');
    assert.equal(page.url(), base + '/');
    assert.equal(await page.locator('#pay-line').innerText(), 'Tea and snacks · Today');
    assert.deepEqual(await entries(page), [], 'a link saves nothing');
    await picture(page, 'sheet-en-390');
    sent.length = 0;
    await page.locator('#pay-add').dblclick();
    await closed(page);
    const [entry, ...more] = await entries(page);
    assert.deepEqual([more.length, entry.amount, entry.item, entry.date, entry.category], [0, 25000, 'Chaayos', today, 'chai_snacks']);
    assert.ok(!sent.some(line => /1234|debited|XX/.test(line)), 'nothing of the message is sent');
    await picture(page, 'saved-en-390');
    await again(page, FIRST);
    await open(page);
    assert.match(await page.locator('.pay-remark').innerText(), /already/);
    await picture(page, 'twice-en-390');
    await page.locator('#pay-no').click();
    await again(page, FIRST + '. Ref 612345678901');
    await open(page);
    assert.match(await page.locator('.pay-remark').innerText(), /may already/, 'the same purchase from another sender');
    await page.keyboard.press('Escape');
    assert.equal((await entries(page)).length, 1);
    const kept = await page.evaluate(() => JSON.stringify([{ ...localStorage }, { ...sessionStorage }, history.state, location.href]));
    assert.ok(!/debited|1234|CHAAYOS/.test(kept), kept);
  },
  async 'a first visit finishes the welcome, then asks'() {
    const { page } = await visitor(null);
    await page.goto(base + link(FIRST));
    await wait(page);
    assert.ok(!await page.locator('#pay-sheet').isVisible());
    await page.locator('#get-started').click();
    await page.locator('#picker-list [value="en-IN"], #picker-list [data-code="en-IN"]').first().check({ force: true });
    await page.locator('#confirm-language').click();
    await open(page);
    assert.equal(await title(page), '₹250 to Chaayos. Add it?');
    await page.locator('#pay-add').click();
    await closed(page);
    assert.equal((await entries(page)).length, 1);
  },
  async 'no payment opens the app without a word'() {
    const { page } = await visitor('en-IN');
    for (const text of ['123456 is your OTP for Rs 500', 'Sale! Rs 200 off', 'Rs 90 paid to Raju failed', '%', '<img src=x onerror=alert(1)>']) {
      await again(page, text);
      await wait(page);
      assert.ok(!await page.locator('dialog[open]').count(), text);
    }
  },
  async 'the nudge of a habit, and Enter'() {
    const { page } = await visitor('en-IN');
    const back = days => new Date(Date.parse(today) - days * 86400000).toISOString().slice(0, 10);
    for (let i = 1; i <= 26; i++) await call(page, '/entries', { request_id: 'e' + i, item: 'Chaayos', amount: 150, category: 'chai_snacks', date: back(i) });
    await again(page, FIRST);
    await open(page);
    await page.locator('#pay-more summary').click();
    await page.locator('#pay-item').press('Enter');
    await closed(page);
    await page.waitForSelector('#slip .habit-nudge');
    await picture(page, 'nudge-en-390');
  },
  async 'the mic only names it'() {
    const { page, sent } = await visitor('en-IN');
    await again(page, 'Rs 45 debited to VPA q12@ybl');
    await open(page);
    sent.length = 0;
    await page.locator('#pay-mic').click();
    await page.waitForTimeout(1500);
    await picture(page, 'mic-en-390');
    await page.locator('#pay-mic').click();
    await page.waitForFunction(() => document.getElementById('pay-item').value.length > 1);
    assert.deepEqual(sent.map(line => line.split(' ').slice(0, 2).join(' ')), ['POST ' + base + '/api/pay/name']);
    assert.ok(!/45|debited/.test(sent[0].replace(/WebKitFormBoundary\w+/g, '').slice(0, 300)));
    assert.equal((await entries(page)).length, 0);
  },
  async 'a hostile name is only text'() {
    const { page } = await visitor('en-IN');
    await again(page, 'Rs 5 debited to javascript:alert(1)<b>x</b> via UPI');
    await open(page);
    assert.equal(await page.locator('#pay-sheet b').count(), 0);
  },
  async 'salary in lower case, then some of it aside'() {
    const { page } = await visitor('en-IN');
    await call(page, '/goals', { request_id: 'g', name: 'New phone', target: 20000, monthly: 2500 });
    await page.goto('about:blank');
    await page.goto(base + link(`rs 45,000.00 credited to a/c xx1234 on ${short} by neft from acme ltd salary. avl bal rs 50,000`));
    await open(page);
    assert.equal(await title(page), '₹45,000 came in from Acme Ltd. Add it?');
    assert.equal(await page.locator('#pay-line').innerText(), 'Salary · Today');
    await picture(page, 'salary-en-390');
    await page.locator('#pay-add').click();
    await page.waitForSelector('#pay-aside');
    assert.equal(await title(page), 'Put some aside first?');
    assert.equal(await page.locator('#pay-aside').innerText(), 'Put ₹2,500 aside');
    await picture(page, 'aside-en-390');
    await page.locator('#pay-aside').click();
    await closed(page);
    const goals = await call(page, '/goals', undefined, 'GET');
    assert.equal(goals.goals[0].saved, 2500);
    const book = await call(page, '/pay/book', undefined, 'GET');
    assert.deepEqual(book.income.map(row => [row.item, row.amount, row.kind]), [['Acme Ltd', 4500000, 'salary']]);
  },
  async 'a friend paid back, and a refund'() {
    const { page } = await visitor('en-IN');
    await again(page, `Rs 900 debited from A/c XX1 on ${short} to Pizza House via UPI`);
    await open(page);
    await page.locator('#pay-add').click();
    await closed(page);
    await again(page, 'You received Rs 300 from Ramesh');
    await open(page);
    assert.equal(await title(page), '₹300 came in from Ramesh. What is it?');
    await picture(page, 'person-en-390');
    await page.locator('#pay-back').click();
    await page.locator('.pay-choices input').first().check();
    await picture(page, 'paidback-en-390');
    await page.locator('#pay-off').click();
    await closed(page);
    assert.equal((await entries(page))[0].amount, 60000);
    await again(page, `Refund of Rs 600 from Pizza House has been credited to your A/c XX1 on ${short}`);
    await open(page);
    await picture(page, 'refund-en-390');
    await page.locator('#pay-off').click();
    await closed(page);
    assert.equal((await entries(page)).length, 0);
    await page.locator('[data-key=undo]').click();
    await wait(page);
    assert.equal((await entries(page)).length, 1);
    assert.equal((await call(page, '/pay/book', undefined, 'GET')).income.length, 0, 'paid back is no income');
  },
  async 'several at once'() {
    const { page } = await visitor('en-IN');
    await again(page, FIRST, `Rs 40 debited to Metro on ${short}. UPI Ref 612345678901`, `Rs 40 debited to Metro on ${short}. UPI Ref 612345678901`,
      `Rs 5,000 debited to Asha on ${short}`, `Rs 5,000 credited to A/c XX9 from Asha on ${short}`, 'OTP 1234', `Rs 800 credited to A/c XX9 as interest on ${short}`);
    await open(page);
    assert.equal(await title(page), '5 payments. Which ones to add?');
    assert.equal(await page.locator('#pay-add').innerText(), 'Add 3');
    await picture(page, 'many-en-390');
    await page.locator('#pay-add').click();
    await closed(page);
    assert.deepEqual((await entries(page)).map(row => row.amount).sort(), [25000, 4000]);
  },
  async 'a card bill, an own transfer and #paid'() {
    const { page } = await visitor('en-IN');
    await again(page, `Payment of Rs 5,000 received on your HDFC Bank Credit Card ending 1234 on ${short}`);
    await open(page);
    await page.locator('#pay-card').click();
    await page.waitForSelector('#money-sheet[open]');
    assert.equal(await page.locator('#money-card').inputValue(), 'HDFC');
    assert.equal(await page.locator('#money-amount').inputValue(), '5000');
    await page.keyboard.press('Escape');
    await again(page, 'Rs 7,000 debited from A/c XX11 to self via IMPS');
    await open(page);
    assert.match(await title(page), /^₹7,000 moved between your own accounts/);
    await page.locator('#pay-no').click();
    await page.evaluate(() => { location.hash = '#paid'; });
    await open(page);
    assert.equal(await title(page), 'Did you just pay for something?');
    await page.locator('#pay-item').fill('Auto');
    await page.locator('#pay-amount').fill('35.50');
    await picture(page, 'paid-en-390');
    await page.locator('#pay-add').click();
    await closed(page);
    assert.equal((await entries(page))[0].amount, 3550);
  },
  async 'cash asks what it bought and is no spending by itself'() {
    const { page } = await visitor('en-IN');
    const cash = `Rs 2,000 withdrawn from A/c XX11 at ATM on ${short}`;
    await again(page, cash);
    await open(page);
    assert.equal(await title(page), '₹2,000 cash taken out. What was it for?');
    await picture(page, 'cash-en-390');
    await page.locator('#pay-add').click();
    assert.ok(await page.locator('#pay-sheet').isVisible(), 'not without saying what it bought');
    await page.locator('#pay-no').click();
    await closed(page);
    assert.deepEqual(await entries(page), []);
    await again(page, cash);
    await open(page);
    await page.locator('#pay-item').fill('Vegetables');
    await page.locator('#pay-amount').fill('300');
    await page.locator('#pay-add').click();
    await closed(page);
    assert.deepEqual((await entries(page)).map(row => [row.item, row.amount]), [['Vegetables', 30000]]);
  },
  async 'a card bill or a purchase'() {
    const { page } = await visitor('en-IN');
    const cred = `Rs 780 debited from HDFC Bank A/c XX1 towards CRED on ${short}`;
    await again(page, cred);
    await open(page);
    assert.equal(await title(page), '₹780 to Cred. Was it a card bill or a purchase?');
    await picture(page, 'doubt-en-390');
    await page.locator('#pay-card').click();
    await page.waitForSelector('#money-sheet[open]');
    assert.equal(await page.locator('#money-card').inputValue(), '', 'the bank that paid is not the card');
    assert.equal(await page.locator('#money-amount').inputValue(), '780');
    await page.keyboard.press('Escape');
    assert.deepEqual(await entries(page), []);
    await again(page, cred);
    await open(page);
    await page.locator('#pay-purchase').click();
    await page.waitForSelector('#pay-add');
    assert.equal(await title(page), '₹780 to Cred. Add it?');
    await page.locator('#pay-add').click();
    await closed(page);
    assert.equal((await entries(page))[0].amount, 78000);
  },
  async 'more than a list holds'() {
    const { page } = await visitor('en-IN');
    await again(page, ...Array.from({ length: 43 }, (_, i) => `Rs ${i + 5} debited to Tea ${i} on ${short}`));
    await open(page);
    assert.match(await page.locator('.pay-remark').innerText(), /^3 more payments did not fit/);
  },
  async 'what other apps share stays on the phone'() {
    const { page } = await visitor('en-IN');
    await page.evaluate(async () => { await navigator.serviceWorker.register('/sw.js'); await navigator.serviceWorker.ready; });
    await page.waitForFunction(() => navigator.serviceWorker.controller);
    const share = fields => page.evaluate(fields => {
      const form = document.createElement('form');
      Object.assign(form, { method: 'post', action: '/shared', enctype: 'multipart/form-data' });
      for (const [name, value] of Object.entries(fields)) {
        const input = document.createElement('input');
        input.name = name;
        if (name === 'picture') {
          const files = new DataTransfer();
          files.items.add(new File([new Uint8Array(500)], 'paid.png', { type: 'image/png' }));
          Object.assign(input, { type: 'file', files: files.files });
        } else input.value = value;
        form.append(input);
      }
      document.body.append(form);
      form.submit();
    }, fields);
    await share({ text: FIRST });
    await open(page);
    assert.equal(await title(page), '₹250 to Chaayos. Add it?');
    await page.keyboard.press('Escape');
    await share({ picture: true });
    await page.waitForSelector('#bill-sheet[open]');
    assert.equal(page.url(), base + '/');
    assert.deepEqual(await page.evaluate(() => caches.keys()), []);
  },
  async 'learning, and leaving out'() {
    const { page } = await visitor('en-IN');
    for (const amount of [11, 12, 13, 14]) {
      await again(page, `Rs ${amount} debited to Q88 STORE on ${short}`.replace('Q88 ', 'KQ '));
      await open(page);
      if (amount === 11) {
        await page.locator('#pay-more summary').click();
        await page.locator('#pay-item').fill('Corner shop');
        await page.locator('#pay-category').selectOption('groceries');
      } else assert.equal(await title(page), `₹${amount} to Corner shop. Add it?`);
      assert.equal(await page.locator('#pay-mic').count(), amount === 14 ? 0 : 1);
      await page.locator('#pay-add').click();
      await closed(page);
    }
    assert.ok((await entries(page)).every(row => row.item === 'Corner shop' && row.category === 'groceries'));
    for (const amount of [21, 22, 23]) {
      await again(page, `Rs ${amount} debited to Spam Shop`);
      await open(page);
      await page.locator('#pay-no').click();
    }
    await page.locator('#pay-mute').click();
    await closed(page);
    await again(page, 'Rs 24 debited to Spam Shop');
    await wait(page);
    assert.ok(!await page.locator('#pay-sheet').isVisible());
  },
  async 'a phone sees the steps first, a desk the picture to scan'() {
    for (const [width, touch, shown] of [[390, false, false], [820, true, false], [1280, true, false], [1280, false, true]]) {
      const { page } = await visitor('en-IN', { width, height: 800 }, { hasTouch: touch, isMobile: touch });
      await page.goto('about:blank');
      await page.goto(base + '/#after-you-pay');
      await page.waitForSelector('#pay-get');
      assert.equal(await page.locator('.pay-scan').isVisible(), shown, `${width} ${touch}`);
      const [get, about] = await page.evaluate(() => ['#pay-get', '.pay-paper > .pay-note'].map(at => document.querySelector(at).getBoundingClientRect().top));
      assert.ok(get < about);
    }
  },
  async 'every entry of the menu can be read on a laptop'() {
    for (const language of ['en-IN', 'hi-IN', 'ta-IN', 'ml-IN', 'kn-IN', 'od-IN']) {
      const { page } = await visitor(language, { width: 1280, height: 800 });
      for (const hash of ['', '#after-you-pay']) {
        await page.goto('about:blank');
        await page.goto(base + '/' + hash);
        await page.waitForSelector('#book:not([hidden])');
        await wait(page);
        const covered = await page.evaluate(() => [...document.querySelectorAll('#menu .menu-entry')].filter(node => node.offsetParent).filter(node => {
          const { left, top, bottom } = node.getBoundingClientRect();
          return ![top + 3, bottom - 3].every(y => node.contains(document.elementFromPoint(left + 30, y)));
        }).map(node => node.id));
        assert.deepEqual(covered, [], language + hash);
      }
    }
  },
  async 'the page and its files'() {
    for (const [language, name] of [['en-IN', 'en'], ['hi-IN', 'hi']]) {
      for (const width of [390, 1280]) {
        const { page } = await visitor(language, { width, height: width === 390 ? 844 : 800 });
        await page.goto('about:blank');
        await page.goto(base + '/#after-you-pay');
        await page.waitForSelector('#pay-heading');
        assert.equal(page.url(), base + '/');
        const wide = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
        assert.ok(wide <= 0, `${language} ${width}: ${wide}`);
        if (pictures) await page.screenshot({ path: `${pictures}/page-${name}-${width}.png`, fullPage: true });
        await page.goto(base + '/');
        await page.evaluate(() => { location.hash = '#after-you-pay'; });
        await page.waitForSelector('#pay-heading');
        await page.locator('#pay-android').click();
        if (pictures && width === 390) await page.screenshot({ path: `${pictures}/android-${name}-${width}.png`, fullPage: true });
        await page.locator('#pay-iphone').click();
        const [file] = await Promise.all([page.waitForEvent('download'), page.locator('#pay-get').click()]);
        assert.equal(file.suggestedFilename(), 'Bahi Khata Payments.shortcut');
        await page.locator('#pay-try').click();
        await open(page);
        await picture(page, `try-${name}-${width}`);
        await page.locator('#pay-add').click();
        await closed(page);
        assert.equal((await entries(page)).length, 0);
      }
    }
  },
  async 'sheets fit every width and doubled text'() {
    for (const language of (process.env.LANGUAGES ?? 'hi-IN,ta-IN,ml-IN,en-IN').split(',')) {
      for (const width of [320, 360, 390, 820, 1280]) {
        for (const double of [false, true]) {
          const { page } = await visitor(language, { width, height: 800 });
          if (double) await page.evaluate(() => { document.documentElement.style.fontSize = '200%'; });
          for (const messages of [[FIRST], [FIRST, 'Rs 40 debited to Metro', 'Rs 90 received from Asha'], ['Rs 70 received from Ramesh Kumar Sharma'],
            ['Credit card bill payment of Rs 70 successful'], ['Rs 2,000 withdrawn from A/c XX11 at ATM'], ['Rs 780 debited towards CRED']]) {
            await again(page, ...messages);
            await open(page);
            const bad = await page.evaluate(() => {
              const sheet = document.getElementById('pay-sheet');
              const small = [...sheet.querySelectorAll('button, summary, .pay-row')].filter(node => node.offsetParent && node.offsetHeight < 44).map(node => node.id || node.className);
              return [sheet.scrollWidth - sheet.clientWidth, document.documentElement.scrollWidth - innerWidth, small.join()];
            });
            assert.ok(bad[0] <= 1 && bad[1] <= 1 && !bad[2], [language, width, double, bad, messages.length].join(' '));
            await page.keyboard.press('Escape');
            await closed(page);
          }
          await page.context().close();
        }
      }
    }
  },
};

let failed = 0;
for (const [name, check] of Object.entries(checks)) {
  if (process.env.ONLY && !new RegExp(process.env.ONLY).test(name)) continue;
  try {
    await check();
    console.log('ok   ' + name);
  } catch (error) {
    failed += 1;
    console.log('FAIL ' + name + '\n' + (error.stack ?? error).split('\n').slice(0, 9).join('\n'));
  }
  await Promise.all(browser.contexts().map(context => context.close()));
}
await browser.close();
process.exitCode = failed ? 1 : 0;
