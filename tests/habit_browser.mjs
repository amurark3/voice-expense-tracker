// The controller supplies an already launched Playwright browser. All requests are
// fulfilled from the checkout, including the books calculated by the real server.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFile } from 'node:fs/promises';

const sizes = [320, 360, 390, 820, 1280, 1680];
const books = `
import json
from app.habits import example, page
from app.i18n import LANGUAGES
from tests.test_habits import TODAY, cover, expense
rows = cover()+[expense(i, 15025) for i in range(8)]
print(json.dumps({code: [example(code), page(rows, [], TODAY, code)] for code in LANGUAGES}))
`;

async function offline(page) {
  await page.route('**/*', async route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/') {
      const html = await readFile('app/static/index.html', 'utf8');
      return route.fulfill({ contentType: 'text/html', body: html.replace(/<script .*?<\/script>/g, '') });
    }
    if (!/^\/static\/(?:i18n\/)?[\w-]+\.(css|js|json)$/.test(path)) return route.abort();
    await route.fulfill({ path: 'app' + path });
  });
  await page.goto('https://habits.invalid/');
}

async function show(page, code, data, double) {
  await page.evaluate(async ({ code, data, double }) => {
    const { useWords, loadWords } = await import('/static/i18n.js');
    const { createHabits } = await import('/static/habits.js');
    const { createGoals } = await import('/static/goals.js');
    const { connectViews, turnTo } = await import('/static/views.js');
    useWords(code, await loadWords(code));
    document.documentElement.style.fontSize = double ? '200%' : '100%';
    document.getElementById('picker').hidden = true;
    document.getElementById('book').hidden = false;
    if (!window.story) {
      const goals = createGoals({});
      window.story = { goals, habits: createHabits({ goals }) };
      connectViews();
    }
    const { goals, habits } = window.story;
    const week = { habits: data, goals: { goals: [], reached: [] }, today: '2027-01-09' };
    habits.sample = data.example ? { language: code, book: data } : null;
    goals.draw(week);
    habits.draw(week);
    turnTo(data.example ? 'habit' : 'habits');
  }, { code, data, double });
}

async function checkPage(page) {
  const issues = await page.locator('#habits').evaluate(root => {
    const errors = [];
    if (root.scrollWidth > root.clientWidth + 1) errors.push('horizontal overflow');
    if (/habits_|hpage_|undefined/.test(root.innerText)) errors.push('missing translation');
    for (const b of root.querySelectorAll('button')) {
      if (b.offsetWidth < 44 || b.offsetHeight < 44 || !b.textContent.trim()) errors.push(b.id);
    }
    return errors;
  });
  assert.deepEqual(issues, []);
}

export async function habitStory(browser, python) {
  const samples = JSON.parse(execFileSync(python, ['-c', books], { encoding: 'utf8' }));
  const page = await browser.newPage({ reducedMotion: 'reduce', serviceWorkers: 'block' });
  try {
    await offline(page);
    for (const [index, [code, [example, own]]] of Object.entries(samples).entries()) {
      for (const double of [false, true]) {
        await page.setViewportSize({ width: sizes[(index + Number(double)) % sizes.length], height: 860 });
        await page.emulateMedia({ colorScheme: double ? 'dark' : 'light' });
        await show(page, code, own, double);
        await checkPage(page);
        await page.locator('#habit-emergency').press('Enter');
        assert.equal(await page.locator('#named-target').inputValue(), String(own.emergency));
        await page.keyboard.press('Escape');
        await show(page, code, example, double);
        await checkPage(page);
        await page.locator('#habit-try').press('Enter');
        await page.locator('#habit-demo').waitFor();
      }
    }
  } finally { await page.close(); }
}
