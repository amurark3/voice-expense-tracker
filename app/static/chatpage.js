// A ruled page. Keep the words as spoken, and the accounts beside them as they stood then.
import { voiceButton } from './chatvoice.js';
import { button, el, icon } from './dom.js';
import { dayName, rupees } from './format.js';
import { habitChart, tryChart } from './habit_charts.js';
import { fill, t } from './i18n.js';
import { categoryNode, nameNode } from './labels.js';

// Use names already known in this language. An old page must never enqueue a translation.
function snapshot(node) {
  node.removeAttribute('data-name');
  return node;
}

const name = text => snapshot(nameNode('bdi', text));
const categoryLabel = key => snapshot(categoryNode('bdi', key));
const money = amount => el('strong', {}, amount == null ? '—' : rupees(amount));
const label = key => el('span', { class: 'unseen' }, t(key) + ' ');
const line = (...parts) => el('div', { class: 'chat-line' }, ...parts);
const slip = (...parts) => el('div', { class: 'chat-card' }, ...parts);
const date = (day, today) => el('time', { datetime: day }, dayName(day, today));

function entry({ item, amount, category, date: day }, today) {
  return el('div', {}, line(name(item), money(amount)),
    el('small', {}, categoryLabel(category), ' · ', date(day, today)));
}

function income({ item, kind, amount, date: day }, today) {
  return el('div', {}, line(el('bdi', {}, item), money(amount)),
    el('small', {}, t('money_in'), ' · ', t(`money_${kind}`), ' · ', date(day, today)));
}

function goal(value, today) {
  return el('div', {}, line(icon('savings'), t('savings_title'), money(value.saving)),
    el('small', {}, date(value.first, today), ' – ', date(value.last, today), ' · ', rupees(value.money)));
}

function pot(value, today) {
  return el('div', {},
    line(icon('savings'), el('bdi', {}, value.name), label('chat_saved'), money(value.saved)),
    el('small', {}, t('chat_target'), ' ', rupees(value.target),
      ' · ', t(value.fixed ? 'chat_fixed' : 'chat_flexible'), value.by && ' ', value.by && date(value.by, today),
      value.first ? ' · ' + t('chat_priority') : null));
}

function change({ before, after }, today, show) {
  const title = before && after ? 'change_changed' : before ? 'change_deleted' : 'change_added';
  return slip(el('small', {}, t(title)),
    before && el('div', { class: 'chat-was' }, label('chat_before'), show(before, today)),
    after && el('div', {}, before && label('chat_after'), show(after, today)));
}

function spending({ start, end, total, count, item, category }, today) {
  const what = el('span', {}, item && name(item), item && category ? ' · ' : null,
    category && categoryLabel(category), !item && !category ? t('all_expenses') : null);
  return slip(el('small', {}, date(start, today), start === end ? null : ' – ', start === end ? null : date(end, today)),
    line(what, money(total)), count > 1 ? el('small', {}, fill('answer_count', { count })) : null);
}

function purchase({ price, item, now, after }) {
  const card = slip(line(item ? name(item) : t('buy_open'), money(price)));
  if (!now) return card;
  const headings = ['today', 'savings_tomorrow', 'savings_title'];
  const rows = ['today', 'tomorrow', 'goal'].map((key, i) => el('tr', {},
    el('th', { scope: 'row' }, t(headings[i])), el('td', {}, money(now[key])), el('td', {}, money(after[key]))));
  card.append(el('table', { 'aria-label': t('buy_open') },
    el('thead', {}, el('tr', {}, el('td'), el('th', { scope: 'col' }, t('buy_now')),
      el('th', { scope: 'col' }, t('buy_after')))), el('tbody', {}, ...rows)));
  return card;
}

function note(turn, today, { undo, undoTry, ask }) {
  const result = el('div', { class: 'chat-note' }, label('chat_title'));
  if (turn.answer) result.append(el('p', { dir: 'auto', lang: turn.language }, turn.answer));
  if (turn.kind === 'gave_up') result.append(el('p', {}, t('gave_up')));
  if (turn.question) result.append(el('p', { class: 'chat-question', dir: 'auto', lang: turn.language }, turn.question));
  const caption = item => turn.answer?.startsWith(item.title) ? null : el('strong', {}, item.title);
  if (turn.habit) result.append(slip(caption(turn.habit), habitChart(turn.habit)));
  if (turn.try) result.append(slip(caption(turn.try), tryChart(turn.try)));
  if (turn.spent) result.append(spending(turn.spent, today));
  if (turn.purchase) result.append(purchase(turn.purchase));
  for (const one of turn.changes) result.append(change(one, today, entry));
  if (turn.income) result.append(change(turn.income, today, income));
  if (turn.goal) result.append(change(turn.goal, today, goal));
  if (turn.pot) result.append(change(turn.pot, today, pot));
  const tools = el('div', { class: 'chat-tools' });
  if (turn.answer || turn.question || turn.changes.length || turn.kind === 'gave_up') {
    tools.append(voiceButton(turn.id));
  }
  for (const text of turn.suggestions ?? []) {
    tools.append(button({ label: text, onClick: () => ask(text) }));
  }
  result.append(tools);
  if (turn.try_undo) {
    result.append(button({ key: 'undo', picture: 'undo', label: t('undo'), onClick: () => undoTry(turn.id) }));
  } else if (turn.status === 'undo') {
    result.append(button({ key: 'undo', picture: 'undo', label: t('undo'), onClick: () => undo(turn.batch_id) }));
  } else if (turn.status) {
    result.append(el('strong', { class: 'chat-status' }, t(turn.status === 'undone' ? 'undone' : 'chat_' + turn.status)));
  }
  return result;
}

function examples(fillBox) {
  return el('div', { class: 'chat-examples' }, el('p', {}, t('first_title')),
    ...['add', 'correct', 'where', 'save', 'buy'].map(key => {
      const text = t(`chat_${key}`);
      return button({ label: text, picture: 'right', onClick: () => fillBox(text) });
    }));
}

/** acts: undo(batch), undoTry(turn), ask(text) sends a suggestion, fillBox(text) only writes it. */
export function drawTurns(place, turns, today, acts) {
  if (!turns.length) return place.replaceChildren(examples(acts.fillBox));
  const pages = [];
  let day;
  for (const turn of [...turns].reverse()) {
    if (day !== turn.day) {
      day = turn.day;
      pages.push(el('section', { class: 'chat-day' }, el('h3', {}, date(day, today))));
    }
    pages.at(-1).append(el('article', { id: 'chat-turn-' + turn.id, tabindex: '-1' },
      el('p', { class: 'chat-said' }, label('you_said'), el('bdi', {}, turn.transcript)),
      note(turn, today, acts)));
  }
  place.replaceChildren(...pages);
}
