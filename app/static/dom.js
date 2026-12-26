// Small helpers for building the page. User content only ever arrives as text.
export const byId = (id) => document.getElementById(id);

export const icon = (name) => byId(`icon-${name}`).content.firstElementChild.cloneNode(true);

/** el('p', { class: 'said' }, 'text', node) */
export function el(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes)) {
    if (value !== false && value != null) node.setAttribute(name, value === true ? '' : value);
  }
  node.append(...children.filter((child) => child != null));
  return node;
}

export function button({ label, picture, onClick, className = 'button', key, hideLabel = false, busy = false }) {
  const node = el('button', { type: 'button', class: className, 'data-key': key, 'aria-label': hideLabel && label,
    'aria-busy': busy && 'true', 'aria-disabled': busy && 'true' },
    busy ? icon('ring') : picture ? icon(picture) : null, hideLabel ? null : el('span', {}, label));
  node.addEventListener('click', onClick);
  return node;
}

export function placeIcons() {
  for (const node of document.querySelectorAll('[data-icon]')) node.prepend(icon(node.dataset.icon));
}

/** The height of a part that lies over the page, for what has to stay clear of it. */
export function measure(name) {
  new ResizeObserver(([{ target }]) => {
    document.documentElement.style.setProperty(`--${name}`, `${Math.ceil(target.offsetHeight)}px`);
  }).observe(byId(name));
}

export const newId = () => {
  if (crypto.randomUUID) return crypto.randomUUID();
  return [...crypto.getRandomValues(new Uint8Array(16))].map((n) => n.toString(16).padStart(2, '0')).join('');
};
