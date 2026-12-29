import { send } from './api.js';
import { byId, el, newId } from './dom.js';
import { action, days } from './goalpage.js';
import { createInsights } from './habit_insights.js';
import { allowed, habitPage } from './habit_page.js';
import { setupNudges } from './habit_nudge.js';
import { rupees } from './habit_charts.js';
import { createPicks } from './habit_swaps.js';
import { fill, language, t } from './i18n.js';
import { waitAt } from './loader.js';
import { addView, goHome, onView, openWeek, takeStep, turnTo, view } from './views.js';

const active = () => ['habits','habit'].includes(view());
const tries = '/habits/tries';
const path = trial => tries + '/' + encodeURIComponent(trial.id);

class HabitBook {
  root = byId('habits');
  generation = 0;
  busy = false;
  started = false;

  arriving = false;
  picks = createPicks();
  insights = createInsights(() => { if (this.isOverview()) this.render(); });
  allowed = allowed;

  constructor({ refresh, saved, goals, buy, month, showPicker }) {
    Object.assign(this, { refresh, saved, goals, buy, month, showPicker });
    addView('habit', { isState: s => this.data && s?.view === 'habit', show: this.show });
    onView(this.arrange);
  }

  draw(week) {
    this.stale = false;
    this.week = week;
    this.data = week.habits;
    byId('menu-habits').hidden = !this.data;
    if (!this.data) {
      this.generation++;
      this.sample = this.pending = this.receipt = null;
      this.root.replaceChildren();
      return;
    }
    setupNudges(this.refresh, this.data.nudges);
    if (this.sample && this.sample.language !== language()) return goHome();
    if (active()) this.render();
  }

  arrange = () => {
    this.root.hidden = !active();
    if (view() !== 'habit') {
      this.generation++;
      this.sample = this.screen = null;
    }
    byId('dock').hidden = Boolean(this.sample);
    byId('book').dataset.example = String(Boolean(this.sample));
    if (active() && this.data) this.render();
    if (this.arriving && view() === 'habits') {
      this.arriving = false;
      queueMicrotask(this.top); // after Back has scrolled to where the page was
    }
    if (this.started && view() === 'habits') {
      this.started = false;
      // After Back has put the focus on the menu.
      queueMicrotask(() => byId('habit-heading')?.focus({ preventScroll: true }));
    }
  };

  render() {
    const focus = this.root.contains(document.activeElement) && document.activeElement.id;
    if (this.stale && !this.sample) {
      this.root.replaceChildren(el('p', { class: 'empty', role: 'alert' }, t('err_start')),
        action('habit-reload', 'button', () => this.refresh(), t('retry')));
      return;
    }
    const data = this.sample ? this.sample.book : this.data;
    const banner = this.sample ? el('aside', { class: 'habit-example' }, el('strong', {}, t('hpage_label')),
      action('habit-exit', 'pot-link', goHome, '‹ ', t('hpage_exit'))) : null;
    const screen = this.screen?.id != null ? data?.findings.findIndex(f => f.id === this.screen.id) : this.screen;
    const waiting = () => this.sample.failed ? el('div', { class: 'habit-paper' },
      el('p', { role: 'alert' }, t('err_start')), action('habit-retry', 'button', this.example, t('retry'))) :
      el('p', { role: 'status', class: 'empty' }, t('mic_working'));
    const parts = data ? habitPage(data, screen, this) : [waiting()];
    this.root.replaceChildren(...[banner, ...parts].filter(Boolean));
    if (focus) (byId(focus) ?? this.root).focus({ preventScroll: true });
    if (this.isOverview()) this.insights.ask(data, this.week.today);
  }

  /** The page with all the habits, the only one that shows what the AI noticed. */
  isOverview = () => active() && this.root.contains(byId('habit-overview'));

  /** What a day was spent on, or nothing while an older server does not tell. */
  bought = date => (this.sample?.book ?? this.data).days_detail?.find(day => day.date === date) ?? null;

  show = state => {
    if (state.example && !this.sample) return this.loadExample(state.screen);
    this.screen = state.screen;
    turnTo('habit');
    window.scrollTo(0, 0);
    (byId('habit-heading') ?? this.root).focus({ preventScroll: true });
  };

  visit = screen => {
    const state = { view: 'habit', screen, example: Boolean(this.sample) };
    takeStep(state);
    this.show(state);
  };

  home = goHome;

  /** After an import: show the habit it brought to light, if there is one. */
  imported = async result => {
    const found = await this.refresh() && this.data?.ready && this.data.findings.length && !this.sample;
    if (!found) return this.saved(result);
    // The rows were looked over a moment ago, and on a phone they would cover the habit.
    const answer = !result.tip || result.answer === t('money_saved') ? result.answer : `${t('money_saved')} ${result.answer}`;
    this.saved({ ...result, changes: [], answer });
    if (view() === 'habits') return this.top();
    this.arriving = true;
    goHome();
  };

  top = () => {
    window.scrollTo(0, 0);
    byId('habit-heading')?.focus({ preventScroll: true });
  };

  all = () => this.visit('all');
  overview = () => this.visit('overview');
  result = () => this.visit('try');
  spent = openWeek;
  open = i => this.visit({ id: (this.sample?.book ?? this.data).findings[i].id });
  back = () => action('habit-back', 'pot-link', () => this.sample ? this.visit(null) : goHome(), '‹ ', t('hpage_title'));
  statement = () => byId('open-statement').click();
  goal = () => this.goals.open();
  putIn = goal => this.goals.jobs.move(goal, 'put');

  balance = data => {
    const { goal, path } = data;
    const current = !data.example && this.week.goals?.goals.find(g => g.id === goal?.id);
    if (current) return current;
    if (!path) return data.example ? { saved: 18500, target: 50000 } : null;
    const [saved] = path.now;
    const left = path.target - saved;
    return { saved, target: path.target, left, by: path.to, rate_day: left / days(path.from, path.to) };
  };

  example = () => this.loadExample(null);

  demo = button => {
    if (!this.sample || !this.root.contains(button)) return;
    const note = el('p', { role: 'status', class: 'pot-tip', id: 'habit-demo' }, t('habits_demo'));
    byId('habit-demo')?.remove();
    (button.parentElement ?? this.root).append(note);
    note.scrollIntoView({ block: 'nearest' });
  };

  dismiss = b => this.write(b, '/habits', 'PATCH', { ask_goal: false });

  choose = (icon, trial) => {
    if (this.sample || !this.data.ask_goal || this.data.goal) return;
    const { findings, emergency } = this.data;
    this.goals.jobs.edit({
      name: icon === 'other' ? '' : t(`goals_${icon}`), icon,
      target: icon === 'emergency' ? emergency : null,
      monthly: findings[0]?.saves || null, habit: true,
      deposit: trial ? { url: path(trial) + '/put', amount: trial.saved } : null,
    });
  };

  async loadExample(screen) {
    const mine = ++this.generation;
    this.sample = { language: language() };
    this.visit(screen);
    try {
      const result = await send('/habits/example?language=' + encodeURIComponent(language()));
      if (mine !== this.generation) return;
      if (!result?.example || !result.ready) throw new Error();
      this.sample.book = result;
      this.render();
      byId('habit-heading').focus({ preventScroll: true });
    } catch {
      if (mine !== this.generation) return;
      this.sample.failed = true;
      this.render();
    }
  }

  report(key) {
    if (!active() || this.sample) return;
    byId('habit-error')?.remove();
    const message = el('p', { id: 'habit-error', role: 'alert', class: 'pot-tip' }, t(key));
    this.root.append(message);
    message.scrollIntoView({ block: 'nearest' });
  }

  async write(button, url, method, fields, check) {
    if (this.busy || this.sample || !this.root.contains(button)) return;
    this.busy = true;
    const end = waitAt(button);
    const snapshot = this.data;
    const balance = this.balance(snapshot);
    try {
      if (check && !await check()) {
        await this.refresh();
        return this.report('hpage_changed');
      }
      const json = method === 'POST' ? this.request(url, fields) : fields;
      const result = await send(url, { method, json });
      if (check && !result?.batch_id) return this.report('bill_save_error');
      this.pending = null;
      if (check) this.confirm(result, snapshot, balance);
      const here = active() && this.root.contains(button) && !this.sample;
      if (here && url === tries) {
        this.started = true;
        goHome();
      }
      if (!await this.refresh()) {
        this.stale = true;
        if (active() && !this.sample) this.render();
      } else if (here && active() && !this.sample && url !== tries) {
        window.scrollTo(0, 0);
        byId('habit-heading')?.focus({ preventScroll: true });
      }
    } catch (error) {
      if (error.code === 'no_visitor') return this.showPicker();
      if (url === tries && ['invalid', 'not_found'].includes(error.code) && await this.refresh()) {
        if (this.data.try?.state === 'running') return goHome();
        return this.report('hpage_changed');
      }
      this.report(['offline', 'limit'].includes(error.code) ? 'err_' + error.code : 'savings_failed');
    } finally { this.busy = false; end(); }
  }

  request(url, fields) {
    const key = JSON.stringify([url, fields]);
    if (this.pending?.key !== key) this.pending = { key, id: newId() };
    return { ...fields, request_id: this.pending.id };
  }

  limited(button, url, method, usual, fields) {
    const input = byId('habit-limit');
    const limit = Number(input.value);
    if (!/^\d+$/.test(input.value) || !Number.isInteger(limit) || limit >= usual) {
      input.setAttribute('aria-invalid', 'true');
      input.focus();
      return this.report('err_invalid');
    }
    return this.write(button, url, method, { ...fields, limit });
  }

  start = (b, f, usual) => f.kind === 'often' ? this.limited(b, tries, 'POST', usual, { finding: f.id }) :
    this.write(b, tries, 'POST', { finding: f.id });
  change = b => this.limited(b, path(this.data.try), 'PATCH', this.data.try.usual, {});
  stop = b => {
    this.stopping = this.data.try.id;
    return this.write(b, path(this.data.try), 'DELETE');
  };
  kept = b => this.write(b, path(this.data.try), 'PATCH', { answer: 'kept' });
  missed = b => this.write(b, path(this.data.try), 'PATCH', { answer: 'missed' });

  // A different first goal or a corrected expense requires another explicit tap.
  put = button => {
    const { try: trial, goal } = this.data;
    return this.write(button, path(trial) + '/put', 'POST', { expected_goal: goal.id, expected_saved: trial.saved }, async () => {
      const latest = await send('/habits');
      return active() && !this.sample && this.root.contains(button) && latest.goal?.id === goal.id && latest.goal.name === goal.name &&
        latest.try?.id === trial.id && latest.try.state === 'kept' && latest.try.saved === trial.saved;
    });
  };

  confirm(result, { try: trial, goal }, balance) {
    const before = balance?.saved;
    this.receipt = { id: trial.id, before, goal: goal.id };
    this.saved({ changes: [], ...result, answer: result.answer ||
      fill('pots_put', { amount: rupees(trial.saved).slice(1), name: goal.name }) });
  }
}

export const createHabits = options => new HabitBook(options);
