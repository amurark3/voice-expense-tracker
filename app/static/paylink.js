// First, parser-blocking script. Strip even a broken link before the book, help or history can copy it.
(() => {
  let deliver, pending;
  function offer(draft) {
    if (!draft) return;
    if (deliver) deliver(draft);
    else pending = draft;
  }
  window.payLinks = job => {
    deliver = job;
    if (pending) job(pending);
    pending = null;
  };
  async function take() {
    const hash = location.hash;
    if (hash !== '#paid' && !hash.startsWith('#pay=')) return;
    history.replaceState(history.state, '', location.pathname + location.search);
    if (hash === '#paid') return offer({ flow: 'expense', item: '', manual: true });
    if (hash.length > 40000) return;
    try {
      const { readPayment } = await import('./paymessage.js');
      offer(readPayment(decodeURIComponent(hash.slice(5).replaceAll('+', ' '))));
    } catch { /* A malformed or incomplete link is not a payment. */ }
  }
  take();
  window.addEventListener('hashchange', take);
  window.addEventListener('popstate', take, true);
})();
