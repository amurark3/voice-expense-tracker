// Amounts get their commas while they are typed, the Indian way: 1,00,000.
import { grouped } from './format.js';

const isAmount = (node) => node?.tagName === 'INPUT' && node.getAttribute('inputmode') === 'decimal';
const without = (text) => text.replaceAll(',', '');

/** The place in the new text that has as many characters before it, not counting commas. */
export function placeAfter(text, count) {
  let place = 0;
  for (let left = count; left > 0 && place < text.length; place += 1) if (text[place] !== ',') left -= 1;
  return place;
}

function write(event) {
  const field = event.target;
  if (!isAmount(field) || event.isComposing) return;
  const text = grouped(field.value);
  if (text === field.value) return;
  const before = without(field.value.slice(0, field.selectionStart)).length;
  field.value = text;
  const place = placeAfter(text, before);
  field.setSelectionRange(place, place);
}

/** Deleting a comma would only bring it back, so the digit beyond it goes. */
function skipComma(event) {
  const field = event.target;
  if (!isAmount(field) || field.selectionStart !== field.selectionEnd) return;
  const place = field.selectionStart;
  if (event.inputType === 'deleteContentBackward' && field.value[place - 1] === ',') field.setSelectionRange(place - 1, place - 1);
  if (event.inputType === 'deleteContentForward' && field.value[place] === ',') field.setSelectionRange(place + 1, place + 1);
}

/** For every form at once, before the form itself reads the amount. */
export function writeAmounts() {
  document.addEventListener('beforeinput', skipComma, true);
  document.addEventListener('input', write, true);
  document.addEventListener('compositionend', write, true);
}
