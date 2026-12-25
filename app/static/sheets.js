// What all bottom sheets share, and the two simple ones: typing a sentence and microphone help.
import { byId } from './dom.js';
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
  const isOutside = (event) => event.target === sheet && event.clientY < sheet.getBoundingClientRect().top;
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

function helpWords() {
  const agent = navigator.userAgent;
  const iphone = /iPhone|iPad|iPod/.test(agent) || (/Macintosh/.test(agent) && navigator.maxTouchPoints > 1);
  if (iphone) return 'mic_help_iphone';
  return /Android/.test(agent) ? 'mic_help_android' : 'mic_help_body';
}

export function openHelp() {
  byId('help-body').textContent = t(helpWords());
  openSheet('help-sheet');
}

export function setUpSheets({ onSentence }) {
  for (const sheet of document.querySelectorAll('.sheet')) {
    closeOnTapOutside(sheet);
    sheet.querySelector('[data-close]').addEventListener('click', () => sheet.close());
  }
  followKeyboard();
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
