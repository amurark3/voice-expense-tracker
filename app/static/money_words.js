import { rupees } from './format.js';
import { t } from './i18n.js';

export const price = paise => rupees(Math.abs(paise) / 100);
export const outstanding = amount => amount === 0 ? t('money_full') : t('money_left') + ' ' + price(amount);
