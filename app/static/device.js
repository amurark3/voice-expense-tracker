// What differs between phones and browsers.
import { fill, t } from './i18n.js';

const agent = navigator.userAgent;
const isApple = /iPhone|iPad|iPod/.test(agent) || (/Macintosh/.test(agent) && navigator.maxTouchPoints > 1);
const isAndroid = /Android/.test(agent);
// Apps that open links in a window of their own, often without a microphone or any setting for it.
const APPS = /Instagram|FBAN|FBAV|FB_IAB|LinkedInApp|Snapchat|Twitter|\bLine\/|; wv\)/;

export function insideAnotherApp() {
  if (APPS.test(agent) || (isApple && !/Safari\//.test(agent))) return true;
  return (isApple || isAndroid) && !navigator.mediaDevices;
}

export const openElsewhere = () => fill('open_in_browser', { browser: isApple ? 'Safari' : 'Chrome' });

export function microphoneHelp() {
  if (insideAnotherApp()) return openElsewhere();
  if (isApple) return t('mic_help_iphone');
  return t(isAndroid ? 'mic_help_android' : 'mic_help_body');
}

export async function copyLink() {
  try {
    await navigator.clipboard.writeText(window.location.href);
    return true;
  } catch {
    return false;
  }
}

/** iPhones otherwise stay quiet, or use the earpiece, after the microphone was open. */
export function soundMode(type) {
  try {
    if (navigator.audioSession) navigator.audioSession.type = type;
  } catch {
    // Only some browsers know this type; sound still works without it.
  }
}
