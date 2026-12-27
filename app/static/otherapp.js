// Pages opened inside another app, such as a chat, often have no microphone.
import { copyLink, insideAnotherApp, openElsewhere } from './device.js';
import { openHelp } from './sheets.js';
import { currentSlip, drawActions, setSlip } from './slip.js';
import { closeAction, copyAction } from './slips.js';

let warned = false;

/** Said once and before anything is saved, because the list stays in the browser it was made in. */
export function warnAboutApp() {
  if (warned || !insideAnotherApp() || currentSlip()) return;
  warned = true;
  let copied = false;
  const copy = async () => {
    copied = await copyLink();
    if (copied) drawActions();
    else openHelp();
  };
  setSlip({ text: openElsewhere(), actions: () => [copyAction(copy, copied), closeAction(() => setSlip(null))] });
}
