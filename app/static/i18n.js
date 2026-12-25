// Every word the page shows comes from here.
import { htmlLang } from './languages.js';

let words = {};
let current = null;

export const language = () => current;
export const t = (key) => words[key] ?? key;
export const fill = (key, values) => t(key).replace(/\{(\w+)\}/g, (_, name) => values[name]);

export async function loadWords(code) {
  const reply = await fetch(`/static/i18n/${code}.json`);
  if (!reply.ok) throw new Error('words');
  return reply.json();
}

export function useWords(code, loaded) {
  words = loaded;
  current = code;
  document.documentElement.lang = htmlLang(code);
  document.title = t('app_title');
  for (const node of document.querySelectorAll('[data-i18n]')) node.textContent = t(node.dataset.i18n);
  for (const node of document.querySelectorAll('[data-i18n-label]')) {
    node.setAttribute('aria-label', t(node.dataset.i18nLabel));
  }
}
