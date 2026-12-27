// Run with node tests/money_layout.mjs on a machine with the project's Playwright browser.
// Serve only local assets in memory. No app boot, API, microphone or account.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { chromium } from 'playwright';

async function fixture(page) {
  await page.route('**/*', route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/static/app.js') return route.fulfill({ contentType: 'text/javascript', body: '' });
    if (!/^\/static\/(?:i18n\/)?[\w.-]+\.(?:html|js|css|svg|png|json)$/.test(path)) return route.abort();
    return route.fulfill({ path: 'app' + path });
  });
  await page.goto('https://ledger.invalid/static/index.html');
  await page.evaluate(async () => {
    const { byId, el, measure, placeIcons } = await import('./dom.js');
    const { drawMenu, markMenu } = await import('./menu.js');
    const { connectMoney, drawMoney } = await import('./money.js');
    const { loadWords, useWords } = await import('./i18n.js');
    placeIcons();
    measure("dock");
    measure("masthead");
    for (const id of ['picker', 'cover', 'pages']) byId(id).hidden = true;
    for (const id of ['book', 'month']) byId(id).hidden = false;
    markMenu('month');
    connectMoney(() => {}, () => '2025-11-26');
    window.showLedger = async (code, size) => {
      const words = await loadWords(code);
      useWords(code, words);
      drawMenu();
      document.documentElement.style.fontSize = size;
      byId('dock').dataset.state = 'done';
      byId('mic-status').textContent = words.mic_done;
      byId('slip').classList.add('filled');
      byId('slip-words').replaceChildren(el('p', { class: 'slip-text' }, words.change_added + ' · Tea ₹30'));
      byId('slip-actions').replaceChildren(el('button', { class: 'button' }, words.undo));
      drawMoney({ month: '2025-11', today: '2025-11-26', money: {
        cards: [{ card: 'Mint', in_book: null, category: null, bills: [], unmatched: [] }], receipts: [], months: [], report: null,
      } });
    };
  });
}

async function checkSidebar(page) {
  const menu = page.locator('#menu');
  const dock = await page.locator('#dock').boundingBox();
  const nav = await menu.boundingBox();
  assert.ok(nav.y + nav.height <= dock.y + 1);
  assert.ok(dock.y + dock.height <= page.viewportSize().height);
  assert.ok((await page.locator('#slip').boundingBox()).height >= 44);
  for (const id of ['open-statement', 'open-add', 'open-income', 'menu-language']) {
    const action = page.locator('#' + id);
    await action.focus();
    await action.click({ trial: true, timeout: 2000 });
    const current = await page.locator('#menu-month').boundingBox();
    assert.ok(current.y >= nav.y - 1 && current.y + current.height <= dock.y + 1);
  }
  await page.locator('#open-income').click();
  assert.equal(await page.evaluate(() => document.activeElement.id), 'money-item');
  await page.keyboard.press('Escape');
}

async function checkChoices(page) {
  await page.locator('#money-payment').press('Enter');
  const sheet = page.locator('#money-sheet');
  assert.ok(await sheet.evaluate(n => n.scrollWidth <= n.clientWidth + 1));
  const answers = sheet.getByRole('radio');
  assert.equal(await answers.count(), 2);
  for (const label of await sheet.locator('fieldset label').all()) {
    assert.ok((await label.boundingBox()).height >= 44);
  }
  await answers.first().focus();
  await page.keyboard.press('ArrowDown');
  assert.ok(await answers.last().isChecked());
  assert.ok(await page.locator('#money-category').isVisible());
  await page.keyboard.press('Escape');
}

const browser = await chromium.launch();
try {
  const page = await browser.newPage({ offline: true, reducedMotion: 'reduce' });
  await fixture(page);
  for (const [width, height] of [[320, 640], [360, 740], [390, 850], [820, 900], [1280, 720], [1280, 850], [1680, 1000]]) {
    await page.setViewportSize({ width, height });
    for (const [code, size, colorScheme] of [['en-IN', '100%', 'light'], ['hi-IN', '200%', 'dark']]) {
      await page.emulateMedia({ colorScheme });
      await page.evaluate(([code, size]) => window.showLedger(code, size), [code, size]);
      if (width >= 900) await checkSidebar(page);
      await checkChoices(page);
    }
  }
} finally {
  await browser.close();
}
