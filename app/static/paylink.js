// First, parser-blocking script. Strip even a broken link before the book, help or history can copy it.
(() => {
  let deliver, pending;
  function offer(found) {
    if (!found) return;
    if (deliver) deliver(found);
    else pending = found;
  }
  window.payLinks = job => {
    deliver = job;
    if (pending) job(pending);
    pending = null;
  };
  /** Some helper apps put the message in the link just as it is. */
  function decoded(text) {
    try { return decodeURIComponent(text.replaceAll('+', ' ')); }
    catch { return text; }
  }
  /** A picture shared from another app waits in the service worker, only until it is fetched. */
  function shared() {
    const worker = navigator.serviceWorker?.controller;
    if (!worker) return;
    const { port1, port2 } = new MessageChannel();
    port1.onmessage = ({ data }) => offer(data && { photo: data });
    worker.postMessage('photo', [port2]);
  }
  async function take() {
    const { hash } = location;
    const known = { '#paid': { manual: true }, '#after-you-pay': { guide: true } }[hash];
    if (!known && hash !== '#shared' && !hash.startsWith('#pay=')) return;
    history.replaceState(history.state, '', location.pathname + location.search);
    // After the page itself has dealt with the same step of the history.
    if (known) return setTimeout(offer, 0, known);
    if (hash === '#shared') return shared();
    if (hash.length > 400000) return;
    try {
      const { readPayments } = await import('./paymessage.js');
      const found = readPayments(decoded(hash.slice(5)));
      if (found.drafts.length) offer(found);
    } catch { /* Not a payment. The app opens as usual. */ }
  }
  take();
  window.addEventListener('hashchange', take);
  window.addEventListener('popstate', take, true);
})();
