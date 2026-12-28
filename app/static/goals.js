// /week is the authority for availability and order. Only detail needs a separate read.
import { send, undoBatch } from './api.js';
import { byId, el, newId } from './dom.js';
import { goalForms } from './goalforms.js';
import { overview } from './goalcards.js';
import { detail } from './goaldetail.js';
import { action } from './goalpage.js';
import { fill, t } from './i18n.js';
import { waitAt } from './loader.js';
import { addView, goHome, landing, onView, openWeek, takeStep, turnTo, view } from './views.js';

const path = goal => '/goals/' + encodeURIComponent(goal.id);
const read = goal => send(path(goal));
const list = data => data ? [...data.goals, ...data.reached] : [];
const visible = () => ['goals', 'pot'].includes(view());

class GoalBook {
  page = byId('goals');
  generation = 0;
  acting = false;
  open = () => {
    if (!this.week?.habits) return goHome();
    takeStep({ view: 'goals' });
    turnTo('goals');
    window.scrollTo(0, 0);
    this.page.focus({ preventScroll: true });
  };

  constructor({ refresh, saved, buy, habit, showPicker }) {
    Object.assign(this, { refresh, saved, showPicker });
    const forms = goalForms({ showPicker, write: this.write, read: this.getDetail, report: this.report, today: () => this.week.today });
    this.jobs = { ...forms, buy, habit: at => habit(Number.isInteger(at) ? at : 0), week: openWeek, select: this.select, open: this.open, first: this.first, undo: this.undo };
    addView('goals', { isState: s => this.week?.goals && s?.view === 'goals', show: () => turnTo('goals') });
    addView('pot', { isState: state => this.week?.goals && state?.pot != null, show: this.show });
    onView(this.drawPage);
  }

  report = key => {
    byId('pot-error')?.remove();
    const alert = el('p', { id: 'pot-error', role: 'alert', class: 'pot-tip' }, t(key));
    this.page.append(alert);
    alert.scrollIntoView({ block: 'nearest' });
  };

  render(...nodes) {
    const focus = this.page.contains(document.activeElement) && document.activeElement.id;
    this.page.replaceChildren(...nodes);
    if (focus) (byId(focus) ?? this.page).focus({ preventScroll: true });
  }

  // A receipt and the page behind it can need the same fresh list of moves.
  getDetail = goal => {
    const key = this.generation + ':' + goal.id;
    if (this.pending?.key === key) return this.pending.result;
    const result = read(goal).finally(() => {
      if (this.pending?.key === key) this.pending = null;
    });
    this.pending = { key, result };
    return result;
  };

  async load(goal, mine) {
    try {
      const full = await this.getDetail(goal);
      if (mine !== this.generation || full.id !== goal.id) return;
      this.render(detail(full, this.week, this.jobs));
    } catch (error) {
      if (mine !== this.generation) return;
      if (error.code === 'no_visitor') return this.showPicker();
      this.render(action('pot-retry', 'button', this.drawPage, t('retry')));
      this.report(error.code === 'offline' ? 'err_offline' : 'err_start');
    }
  }

  drawPage = () => {
    this.generation++;
    this.page.hidden = !visible();
    if (!visible() || !this.week?.goals) return;
    if (view() === 'goals') return this.render(...overview(this.week, this.jobs));
    const goal = list(this.week.goals).find(g => g.id === this.selected);
    if (!goal) return this.open();
    return this.load(goal, this.generation);
  };

  show = state => {
    this.selected = state.pot;
    this.render(el('p', { class: 'empty', role: 'status' }, t('mic_working')));
    turnTo('pot');
    window.scrollTo(0, 0);
    this.page.focus({ preventScroll: true });
  };

  select = goal => {
    takeStep({ pot: goal.id });
    this.show({ pot: goal.id });
  };

  write = async (url, method, body, request_id, before) => {
    const old = list(this.week.goals);
    const remove = method === 'DELETE';
    const options = remove ? { method } : { method, json: { ...body, request_id } };
    const result = await send(remove ? url + '?request_id=' + encodeURIComponent(request_id) : url, options);
    if (result.batch_id && !before) this.saved({ changes: [], ...result, answer: result.answer ||
      (remove ? fill('pots_remove', { name: old.find(goal => path(goal) === url)?.name ?? '' }) : t('mic_done')) });
    if (remove || url.endsWith('/first')) this.open();
    if (!await this.refresh()) return this.report('err_start');
    if (before || remove) return;
    // A starting balance or a smaller target can fill the pot in one step.
    const reached = this.week.goals?.reached.filter(g => !old.some(o => o.id === g.id && o.state === 'reached'));
    if (reached?.length !== 1) return;
    const [goal] = reached;
    if (path(goal) === url || (url === '/goals' && goal.name === body.name)) {
      return old.find(o => o.id === goal.id) ?? { ...goal, saved: 0 };
    }
  };

  async act(button, job) {
    if (this.acting) return;
    this.acting = true;
    const end = waitAt(button);
    try { await job(); }
    catch (error) {
      if (error.code === 'no_visitor') this.showPicker();
      else this.report(error.code === 'undo_conflict' ? 'err_undo_conflict' : 'savings_failed');
    } finally { this.acting = false; end(); }
  }

  undo = (id, button) => this.act(button, async () => {
    await undoBatch(id);
    if (!await this.refresh()) this.report('err_start');
  });

  first = (goal, button) => this.act(button, () => this.write(path(goal) + '/first', 'POST', {}, newId()));

  draw(latest) {
    this.week = latest;
    const enabled = Boolean(latest.goals);
    byId('menu-goals').hidden = !enabled;
    if (!enabled) { this.page.replaceChildren(); byId('named-sheet').close(); }
    landing(enabled, latest.habits);
    this.drawPage();
  }

  async voice(result, previous) {
    if (!this.week?.goals || !previous || result?.kind !== 'saved' || result.changes.length || document.querySelector('dialog[open]')) return;
    const old = list(previous);
    const changed = list(this.week.goals).filter(g => !old.some(o => o.id === g.id && g.saved === o.saved));
    if (changed.length !== 1) return;
    const [goal] = changed;
    const before = old.find(g => g.id === goal.id);
    if (!before && goal.state !== 'reached') return this.jobs.welcome(goal, result.transcript);
    const mine = this.generation;
    const full = await this.getDetail(goal).catch(() => null);
    if (full && this.generation === mine && !document.querySelector('dialog[open]')) this.jobs.receipt(full, before ?? { saved: 0 });
  }
}

export const createGoals = options => new GoalBook(options);
