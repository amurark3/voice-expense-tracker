// The slider beside the typed price. Both hold the same amount, and the typed one is the exact one.
import { grouped, readAmount, rupees } from './format.js';

const LEAST = 10000; // rupees at the right end, for a price below that
const MOST = 1000000; // what an expense can come to
const STEPS = 100;
const ROUND = [1, 2, 5, 10];

/** A round amount for the right end, with room to slide a little further than the price. */
export function topFor(price) {
  if (price < LEAST) return LEAST;
  const size = 10 ** Math.floor(Math.log10(price));
  return Math.min(MOST, ROUND.map((n) => n * size).find((n) => n >= price * 1.2) ?? 20 * size);
}

export function createSlide(slide, field, end) {
  let top = LEAST;

  function show(price) {
    slide.max = String(top);
    slide.step = String(top / STEPS);
    slide.value = String(price);
    slide.setAttribute('aria-valuetext', rupees(price));
    slide.style.setProperty('--at', `${Math.min(100, (100 * price) / top)}%`);
    end.textContent = rupees(top);
  }

  function follow() {
    const price = readAmount(field.value) ?? 0;
    top = topFor(price);
    show(price);
  }

  field.addEventListener('input', follow);
  slide.addEventListener('input', () => {
    const price = Number(slide.value);
    field.value = price ? grouped(price) : '';
    show(price);
  });
  // Let go at the right end: there is more to the right from now on.
  slide.addEventListener('change', () => { if (Number(slide.value) >= top) follow(); });
  return { follow };
}
