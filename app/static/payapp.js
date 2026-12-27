// The app on an Android Home Screen, where other apps can share a payment with it. iPhones have no such sharing.
let prompt = null;

/** Only for sharing. It keeps no page and no data. */
function listen() {
  navigator.serviceWorker?.register('/sw.js').catch(() => { /* Sharing is not there, and all else works. */ });
}

export const canInstall = () => Boolean(prompt);

export async function install(done) {
  const asked = prompt;
  prompt = null;
  await asked.prompt();
  done();
}

window.addEventListener('beforeinstallprompt', event => {
  event.preventDefault();
  prompt = event;
});
window.addEventListener('appinstalled', listen);
if (/Android/.test(navigator.userAgent) && window.matchMedia('(display-mode: standalone)').matches) listen();
