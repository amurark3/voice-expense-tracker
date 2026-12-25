// Quick choices beside a date field: today, yesterday and the day before.
import { button } from './dom.js';
import { t } from './i18n.js';
import { shiftDay } from './sums.js';

const CHOICES = ['today', 'yesterday', 'two_days_ago'];

/** Returns a function that draws them for a given today. */
export function createDayChoices(field, place) {
  const mark = () => {
    for (const node of place.children) node.setAttribute('aria-pressed', String(node.dataset.key === field.value));
  };
  field.addEventListener('input', mark);
  field.addEventListener('change', mark);
  return (today) => {
    place.replaceChildren(...CHOICES.map((name, ago) => {
      const day = shiftDay(today, -ago);
      return button({ label: t(name), className: 'day-choice', key: day, onClick: () => { field.value = day; mark(); } });
    }));
    mark();
  };
}
