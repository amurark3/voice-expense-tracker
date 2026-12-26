// Nodes that hold a name. The mark lets the name change in place once it is known in the language of the page.
import { el } from './dom.js';
import { categoryName, customName } from './format.js';
import { shownName } from './names.js';

export const nameNode = (tag, name, attributes = {}) => el(tag, { ...attributes, 'data-name': name }, shownName(name));

export const categoryNode = (tag, key, attributes = {}) =>
  el(tag, { ...attributes, 'data-name': customName(key) }, categoryName(key));
