// The sheet to change, delete or add one expense by hand. None of it needs Sarvam.
import { addEntry, deleteEntry, editEntry } from './api.js';
import { createDayChoices } from './daychoice.js';
import { byId, el, newId } from './dom.js';
import { CATEGORIES, grouped, readAmount } from './format.js';
import { t } from './i18n.js';
import { categoryNode } from './labels.js';
import { during } from './loader.js';
import { askForNames, chooseName, shownName } from './names.js';
import { closeSheet, openSheet } from './sheets.js';

const NEW = 'new category';
const field = (name) => byId(`entry-${name}`);

/** onDone(result, id) after a save; onFailed(code) for failures the sheet cannot explain by itself. */
export function createEntrySheet({ onDone, onFailed }) {
  let entry = null; // null while adding
  let shownItem = ''; // the entry's name in the language of the page, as it was filled in
  let busy = false; // a second tap while something is sent does nothing
  let last = { sent: null, id: null };
  let complaint = null; // the code of what the sheet complains about
  const drawDayChoices = createDayChoices(field('date'), field('days'));

  function fillCategories(customs, chosen) {
    const option = (key) => categoryNode('option', key, { value: key });
    field('category').replaceChildren(
      ...[...customs, ...CATEGORIES.filter((key) => key !== 'other')].map(option),
      // Left alone while adding, "other" is not sent, and the server uses what it has learned.
      option('other'), el('option', { value: NEW }, `+ ${t('new_category')}`));
    field('category').value = chosen;
  }

  const nameSheet = () => { field('title').textContent = t(entry ? 'edit_title' : 'add_title'); };

  /** After a change of language. What was typed and chosen stays; only a name that was left alone changes with the page. */
  function redraw(week) {
    if (!byId('entry-sheet').open) return;
    nameSheet();
    const isUntouched = entry && field('item').value === shownItem;
    if (entry) shownItem = shownName(entry.item);
    if (isUntouched) field('item').value = shownItem;
    drawDayChoices(week.today);
    fillCategories(week.customs, field('category').value);
    sayComplaint();
    askForNames();
  }

  /** day: filled in for a new expense */
  function open(one, week, day = week.today, purchase = {}) {
    entry = one;
    last = { sent: null, id: null };
    nameSheet();
    shownItem = entry ? shownName(entry.item) : (purchase.thing ?? '');
    field('item').value = shownItem;
    field('amount').value = grouped(entry?.amount ?? purchase.amount ?? '');
    field('date').value = entry?.date ?? day;
    field('date').max = week.today;
    drawDayChoices(week.today);
    field('new').value = '';
    field('new-row').hidden = true;
    field('delete').hidden = !entry;
    fillCategories(week.customs, entry?.category ?? purchase.category ?? 'other');
    complain(null);
    openSheet('entry-sheet');
    askForNames();
  }

  const sayComplaint = () => { field('error').textContent = complaint ? t(`err_${complaint}`) : ''; };

  function complain(code, ...wrong) {
    complaint = code;
    sayComplaint();
    for (const name of ['item', 'amount', 'date', 'new']) {
      field(name).setAttribute('aria-invalid', String(wrong.includes(name)));
    }
    if (wrong.length) field(wrong[0]).focus();
  }

  function read() {
    const chosen = field('category').value;
    const values = {
      item: field('item').value.trim(),
      amount: readAmount(field('amount').value),
      date: field('date').value,
      category: chosen === NEW ? field('new').value.trim() : chosen,
    };
    const wrong = [
      !values.item && 'item', values.amount === null && 'amount',
      (!values.date || values.date > field('date').max) && 'date', !values.category && 'new',
    ].filter(Boolean);
    return { values, wrong };
  }

  /** Only what the user changed: a category that is sent counts as their choice, and a name in another
   * language that was left alone must not replace the words that were said. */
  function changed(values) {
    const before = entry ? { ...entry, item: shownItem } : { category: 'other' };
    return Object.fromEntries(Object.entries(values).filter(([name, value]) => value !== before[name]));
  }

  /** The same thing sent again keeps its id, so that a retry never saves twice. */
  async function run(sent, job) {
    if (last.sent !== sent) last = { sent, id: newId() };
    busy = true;
    try {
      const result = await job(last.id);
      closeSheet('entry-sheet');
      onDone(result);
    } catch (error) {
      complain(error.code ?? 'unavailable');
      onFailed(error.code);
    } finally {
      busy = false;
    }
  }

  field('form').addEventListener('submit', (event) => {
    event.preventDefault();
    if (busy) return;
    const { values, wrong } = read();
    if (wrong.length) {
      const onlyNames = wrong.every((name) => name === 'item' || name === 'new');
      complain(onlyNames ? 'no_name' : 'invalid', ...wrong);
      return;
    }
    complain(null);
    const fields = changed(values);
    if (entry && !Object.keys(fields).length) {
      closeSheet('entry-sheet');
      return;
    }
    during(field('save'), run(JSON.stringify(fields), async (id) => {
      const result = await (entry ? editEntry(entry.id, fields, id) : addEntry(fields, id));
      // A corrected name is right for this page, also when a translation says otherwise.
      if (entry && fields.item) chooseName(fields.item);
      return result;
    }));
  });
  field('delete').addEventListener('click', () => {
    if (!busy) during(field('delete'), run('delete', (id) => deleteEntry(entry.id, id)));
  });
  field('category').addEventListener('change', () => {
    const wantsNew = field('category').value === NEW;
    field('new-row').hidden = !wantsNew;
    if (wantsNew) field('new').focus();
  });

  return { open, redraw };
}
