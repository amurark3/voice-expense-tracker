// Draws the month: the cover with its columns, the chosen day, the split between categories and the expenses.
import { categoryBar, createDayChart } from './chart.js';
import { button, byId, el, icon } from './dom.js';
import { dayName, rupees } from './format.js';
import { fill, t } from './i18n.js';
import { categoryNode } from './labels.js';
import { askForNames } from './names.js';
import { columns, comparison, isCut, shares, shiftDay } from './sums.js';
import { day as daySection, LONG_AMOUNT, row } from './week.js';

const TOP = 6;
const TOP_ROOMY = 14; // on a wide screen
const inPage = (name) => byId(`month-${name}`);
const amountFor = (found, category) => found.categories.find((one) => one.category === category).amount;
const amountOn = (found, day) => found.days.find((one) => one.date === day)?.amount ?? 0;

export function monthName(month) {
  const [year, number] = month.split('-').map(Number);
  return fill('month_year', { month: t(`month_${number}`), year });
}

/** actions: isRoomy(), choose({ day, category }), showAll(open), add(day), openEntry(entry), retry() */
export function createMonthPage(actions) {
  const news = byId('month').appendChild(el('p', { class: 'unseen', role: 'status' })); // stays, or it would not be read out
  const drawDays = createDayChart(inPage('days'), (day) => actions.choose({ day }));

  function drawCover(found, { day }) {
    const total = inPage('total');
    total.textContent = rupees(found.total);
    total.style.setProperty('--digits', total.textContent.length);
    const than = comparison(found);
    inPage('than').textContent = than ? fill(than.key, { amount: rupees(than.amount) }) : '';
    drawDays(columns(found), day, found.today);
  }

  /** For screen readers: the chosen day or category or the whole month, with its amount. A new month's name is read out by itself. */
  function tell(found, { day, category }, isNewMonth) {
    const amount = rupees(day ? amountOn(found, day) : category ? amountFor(found, category) : found.total);
    const chosen = day ? dayName(day, found.today) : category && categoryNode('span', category).textContent;
    const words = chosen ? [chosen, amount]
      : [isNewMonth ? null : monthName(found.month), amount, inPage('than').textContent];
    // The column that has the focus says its day and amount already.
    const isRead = day && document.activeElement?.dataset.key === day;
    const text = isRead ? '' : words.filter(Boolean).join(', ');
    if (news.textContent !== text) news.textContent = text;
  }

  function cutNote(entries, amount) {
    return isCut(entries, amount) ? el('p', { class: 'month-note' }, t('older_not_listed')) : null;
  }

  const clearAction = () => button({ label: t('clear_filter'), picture: 'close', key: 'clear', onClick: () => actions.choose({}) });

  const stepTo = (day, picture, label, possible) => {
    const node = button({ label: t(label), picture, className: 'icon-button', key: label, hideLabel: true, onClick: () => actions.choose({ day }) });
    node.disabled = !possible;
    return node;
  };

  function drawDay(found, { day }) {
    if (!day) return [];
    const entries = found.entries.filter((entry) => entry.date === day);
    const amount = amountOn(found, day);
    const [before, after] = [shiftDay(day, -1), shiftDay(day, 1)];
    return [
      el('div', { class: 'filter' }, el('div', { class: 'day-turn' },
        stepTo(before, 'left', 'previous_day', before.startsWith(found.month)),
        el('h2', {}, el('span', {}, dayName(day, found.today)), ' ', el('span', { class: 'amount' }, rupees(amount))),
        stepTo(after, 'right', 'next_day', after.startsWith(found.month) && after <= found.today)),
      el('div', { class: 'month-actions' },
        button({ label: t('add_on_day'), picture: 'plus', className: 'button primary', key: 'add', onClick: () => actions.add(day) }),
        clearAction())),
      entries.length ? el('ul', { class: 'pages filled' }, ...entries.map((entry) => row(entry, actions.openEntry)))
        : amount ? null : el('p', { class: 'month-note' }, t('nothing_on_day')),
      cutNote(entries, amount),
    ];
  }

  function drawSplit(found, { category, all }) {
    if (!found.categories.length) return [];
    const every = shares(found.categories, found.total);
    const top = actions.isRoomy() ? TOP_ROOMY : TOP;
    const isDeep = every.findIndex((share) => share.category === category) >= top;
    const open = all || isDeep;
    const rows = open ? every : every.slice(0, top);
    const more = every.length > top && !isDeep ? button({
      label: open ? t('show_fewer') : fill('show_all', { count: every.length }),
      picture: open ? 'fewer' : 'more', className: 'button quiet', key: 'all', onClick: () => actions.showAll(!open),
    }) : null;
    more?.setAttribute('aria-expanded', String(open));
    return [el('h2', {}, t('by_category')),
      el('ul', { class: 'split' }, ...rows.map((share) => categoryBar(share, category, (one) => actions.choose({ category: one })))), more];
  }

  /** Says which category the list is cut down to, and stays in sight as long as it is. */
  const chosenHead = (category, amount) => el('div', { class: 'filter list-head' }, icon('filter'),
    el('h2', {}, categoryNode('span', category), ' ', el('span', { class: 'amount' }, rupees(amount))), clearAction());

  function drawList(found, { day, category }) {
    if (day) return [];
    if (!found.entries.length) {
      return [el('p', { class: 'month-note' }, t(found.month === found.last ? 'nothing_this_month' : 'nothing_that_month'))];
    }
    const listed = category ? found.entries.filter((entry) => entry.category === category) : found.entries;
    const amount = category ? amountFor(found, category) : found.total;
    const daily = new Map(found.days.map((one) => [one.date, one.amount]));
    const dates = [...new Set(listed.map((entry) => entry.date))];
    return [
      category ? chosenHead(category, amount) : el('div', { class: 'list-head' }, el('h2', {}, t('all_expenses'))),
      el('div', { class: 'pages filled' }, ...dates.map((date) => daySection(
        date, listed.filter((entry) => entry.date === date), found.today, actions.openEntry, category ? undefined : daily.get(date)))),
      cutNote(listed, amount),
    ];
  }

  function widen() {
    const isLong = [...inPage('pages').querySelectorAll('.pages .amount')].some((one) => one.textContent.length > LONG_AMOUNT);
    for (const list of inPage('pages').querySelectorAll('.pages')) list.classList.toggle('wide', isLong);
  }

  /** The list is drawn anew, so what had the focus gets it back. */
  function keepFocus(draw) {
    const focused = document.activeElement;
    const { key, entry } = byId('month').contains(focused) ? focused.dataset : {};
    draw();
    // At the first month and the last, the button that led there is switched off.
    if ([inPage('before'), inPage('after')].includes(focused) && focused.disabled) inPage('name').focus({ preventScroll: true });
    else if (key || entry) focusOn((node) => (key ? node.dataset.key === key : node.dataset.entry === entry));
  }

  function focusOn(isWanted) {
    const node = [...byId('month').querySelectorAll('[data-key], [data-entry]')].find(isWanted);
    (node?.disabled === false ? node : inPage('name')).focus({ preventScroll: true });
  }

  /** found: the month from the server. chosen: { day, category, all }. isTold: whether screen readers should hear of it. */
  function draw(found, chosen, isTold = true) {
    const isNewMonth = inPage('name').textContent !== monthName(found.month);
    keepFocus(() => {
      inPage('name').textContent = monthName(found.month);
      inPage('before').disabled = found.month <= found.first;
      inPage('after').disabled = found.month >= found.last;
      drawCover(found, chosen);
      actions.drawMoney?.(found);
      for (const [name, parts] of [['day', drawDay], ['split', drawSplit], ['list', drawList]]) {
        const nodes = parts(found, chosen).filter(Boolean);
        inPage(name).hidden = !nodes.length;
        inPage(name).replaceChildren(...nodes);
      }
      inPage('list').classList.toggle('whole', !chosen.category && found.entries.length > 0);
      widen();
    });
    if (isTold) tell(found, chosen, isNewMonth);
    askForNames();
  }

  /** Before the first month has arrived. month: null when it is not known yet. */
  function drawWaiting(month) {
    inPage('name').textContent = month ? monthName(month) : '';
    news.textContent = '';
    actions.drawMoney?.(null);
    for (const name of ['total', 'than', 'days', 'day', 'split', 'list']) inPage(name).replaceChildren();
    inPage('days').removeAttribute('aria-label');
    inPage('before').disabled = true;
    inPage('after').disabled = true;
  }

  /** note: a translation key, or null */
  function setNote(note, canRetry = false) {
    const words = note ? [el('p', { class: canRetry ? null : 'waiting' }, canRetry ? null : icon('ring'), t(note))] : [];
    inPage('status').replaceChildren(...words, ...(canRetry
      ? [button({ label: t('retry'), picture: 'retry', onClick: actions.retry })] : []));
  }

  /** Another month is on its way, and what is still shown belongs to the last one. */
  const setTurning = (isTurning) => byId('month').setAttribute('aria-busy', String(isTurning));

  return { draw, drawWaiting, setNote, setTurning, focusEntry: (id) => focusOn((node) => node.dataset.entry === String(id)) };
}
