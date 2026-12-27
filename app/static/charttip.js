// The exact amounts of whatever the pointer or the focus is on. They are in the names of the marks too, so this is not read out.
import { el } from './dom.js';

const GAP = 8; // px from the mark and from the edges of the window

/** place: the part of the page whose marks have tips, as lines of data-tip. */
export function createTips(place) {
  const tip = place.appendChild(el('div', { class: 'chart-tip', 'aria-hidden': 'true', hidden: true }));

  /** lines: [amount, what it is for]. at: { left, right, top, bottom } in the window. */
  function show(lines, at) {
    tip.replaceChildren(...lines.map(([amount, about]) => el('p', {}, el('strong', {}, amount), about && ` ${about}`)));
    tip.hidden = false;
    const { offsetWidth: width, offsetHeight: height } = tip;
    const left = (at.left + at.right - width) / 2;
    const above = at.top - height - GAP;
    tip.style.left = `${Math.max(GAP, Math.min(left, document.documentElement.clientWidth - width - GAP))}px`;
    tip.style.top = `${above > GAP ? above : at.bottom + GAP}px`;
  }

  const hide = () => { tip.hidden = true; };
  const marked = (event) => event.target.closest?.('[data-tip]');

  function open(event) {
    const mark = marked(event);
    // A tap opens what is behind the mark, which says the amount itself.
    if (!mark || event.pointerType === 'touch' || (event.type === 'focusin' && !mark.matches(':focus-visible'))) return;
    show(mark.dataset.tip.split('\n').map((line) => line.split('\t')), mark.getBoundingClientRect());
  }

  for (const name of ['pointerover', 'focusin']) place.addEventListener(name, open);
  for (const name of ['pointerout', 'focusout']) place.addEventListener(name, (event) => { if (marked(event)) hide(); });
  window.addEventListener('scroll', hide, { passive: true });
  place.addEventListener('keydown', (event) => { if (event.key === 'Escape') hide(); });
  return { show, hide };
}

/** For data-tip: [[amount, what it is for]] */
export const tipText = (lines) => lines.map((line) => line.join('\t')).join('\n');
