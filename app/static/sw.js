// Receives what other apps share with Bahi Khata, so that it reaches the page without going to any server.
// It answers nothing else and keeps nothing: a picture waits in memory until the page that opens asks for it.
let picture = null;

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));

async function received(request) {
  let next = '/';
  try {
    const form = await request.formData();
    picture = form.getAll('picture').find(file => file.size && /^image\/(?:jpeg|png)$/.test(file.type)) ?? null;
    const text = ['title', 'text'].map(key => form.get(key)).filter(Boolean).join(' ');
    next = picture ? '/#shared' : '/#pay=' + encodeURIComponent(text);
  } catch { /* Then the app just opens. */ }
  return Response.redirect(next, 303);
}

self.addEventListener('fetch', event => {
  const { method, url } = event.request;
  if (method === 'POST' && new URL(url).pathname === '/shared') event.respondWith(received(event.request));
});

self.addEventListener('message', event => {
  if (event.data !== 'photo') return;
  event.ports[0].postMessage(picture);
  picture = null;
});
