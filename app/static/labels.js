// Nodes that hold a name. The mark lets the name change in place once it is known in the language of the page.
import { el } from './dom.js';
import { categoryName, customName } from './format.js';
import { t } from './i18n.js';
import { shownBeside, shownName } from './names.js';

export const nameNode = (tag, name, attributes = {}) => el(tag, { ...attributes, 'data-name': name }, shownName(name));

/** Two names on one line, as nodes that stay different when both are shown alike. */
export const namePair = (one, other) => [[one, other], [other, one]].map(([name, unlike]) =>
  el('span', { 'data-name': name, 'data-unlike': unlike }, shownBeside(name, unlike)));

export const categoryNode = (tag, key, attributes = {}) =>
  el(tag, { ...attributes, 'data-name': customName(key) }, categoryName(key));

/** The same for two categories, where one of them may be the app's own. */
export const categoryPair = (one, other) => [[one, other], [other, one]].map(([key, unlike]) => {
  if (customName(key) === null) return categoryNode('span', key);
  const beside = customName(unlike) ?? categoryName(unlike);
  return el('span', { 'data-name': key, 'data-unlike': beside }, shownBeside(key, beside));
});

/** The parts of a sentence, where a gap may be filled with a node. Names stay text this way. */
export const phrase = (key, values = {}) =>
  t(key).split(/\{(\w+)\}/).map((part, index) => (index % 2 ? values[part] : part)).filter((part) => part !== '');
