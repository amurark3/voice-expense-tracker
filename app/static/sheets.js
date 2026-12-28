// What all bottom sheets share, and the two simple ones: typing a sentence and microphone help.
import { writeDates } from './dates.js';
import { byId } from './dom.js';
import { copyLink, insideAnotherApp, microphoneHelp } from './device.js';
import { t } from './i18n.js';

/** The dialog element itself keeps focus inside, closes on Escape and gives focus back. */
export function openSheet(id) {
  const sheet = byId(id);
  if (!sheet.open) sheet.showModal();
}

export const closeSheet = (id) => byId(id).close();

function closeOnTapOutside(sheet) {
  // Both ends of the tap must be outside, so that dragging out of a field closes nothing.
  let outside = false;
  const isOutside = ({ target, clientX, clientY }) => {
    const box = sheet.getBoundingClientRect();
    return target === sheet && (clientY < box.top || clientY > box.bottom || clientX < box.left || clientX > box.right);
  };
  sheet.addEventListener('pointerdown', (event) => { outside = isOutside(event); });
  sheet.addEventListener('click', (event) => { if (outside && isOutside(event)) sheet.close(); });
}

/** iPhones lay the keyboard over the page, so sheets are lifted by its height. */
function followKeyboard() {
  const view = window.visualViewport;
  if (!view) return;
  const lift = () => {
    const covered = view.scale > 1.01 ? 0 : Math.max(0, window.innerHeight - view.height - view.offsetTop);
    document.documentElement.style.setProperty('--keyboard', `${Math.round(covered)}px`);
  };
  view.addEventListener('resize', lift);
  view.addEventListener('scroll', lift);
}

/** Also called after a change of language, for when it is open. */
export function drawHelp() {
  byId('help-body').textContent = microphoneHelp();
  byId('help-link').hidden = !insideAnotherApp();
  byId('page-link').value = window.location.href;
  byId('copy-link').textContent = t('copy_link');
}

export function openHelp() {
  drawHelp();
  openSheet('help-sheet');
}

/** Where copying is refused, the address is there to be copied by hand. */
async function copyFromHelp() {
  const copied = await copyLink();
  if (copied) byId('copy-link').textContent = t('copied');
  else byId('page-link').select();
}

export function setUpSheets({ onSentence }) {
  for (const sheet of document.querySelectorAll('.sheet')) {
    closeOnTapOutside(sheet);
    sheet.querySelector('[data-close]').addEventListener('click', () => sheet.close());
  }
  writeDates();
  followKeyboard();
  byId('copy-link').addEventListener('click', copyFromHelp);
  byId('help-typed').addEventListener('click', () => {
    closeSheet('help-sheet');
    openSheet('typed-sheet');
  });

  const text = byId('typed-text');
  byId('typed-form').addEventListener('submit', (event) => {
    event.preventDefault();
    const sentence = text.value.trim();
    if (!sentence) {
      text.focus();
      return;
    }
    closeSheet('typed-sheet');
    onSentence(sentence);
  });
  text.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    byId('typed-form').requestSubmit();
  });
}

export function clearSentence() {
  byId('typed-text').value = '';
}
