// After "Not mine" three times for one name: should its messages be left out from now on?
import { fill, t } from './i18n.js';
import { leaveOut } from './paymemory.js';
import { actions, close, press, show } from './paysheet.js';

export function muteQuestion({ payee, item }) {
  show(fill('pay_mute_ask', { name: item || payee }), actions(
    press('keep', t('pay_keep'), close),
    press('mute', t('pay_mute'), async () => { await leaveOut(payee); close(); }, 'button primary')));
}
