// All three forms share the current book. Only a saved entry or goal has an Undo.
import { watchChanges } from './bookchanges.js';
import { createBuySheet } from './buysheet.js';
import { createEntrySheet } from './entry.js';
import { createSavings } from './savings.js';
import { closeSheet } from './sheets.js';

export function bookForms({ today, week, refresh, saved, showPicker }) {
  function onDone(result) {
    saved(result);
    refresh();
  }

  function onFailed(code) {
    if (code === 'no_visitor') showPicker();
    else refresh();
  }

  const sheet = createEntrySheet({
    onDone,
    onFailed: (code) => {
      if (code === 'no_visitor') closeSheet('entry-sheet');
      onFailed(code);
    },
  });
  const buy = createBuySheet({ refresh, onBought: (purchase) => sheet.open(null, week(), today(), purchase) });
  const savings = createSavings({ today, onDone, onFailed });

  watchChanges(() => { if (week()) refresh(); });
  return { sheet, buy, savings };
}
