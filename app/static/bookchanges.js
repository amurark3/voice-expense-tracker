// Two windows can be visible together. Send only a tap to refresh, never any of the book.
let channel = null;

export function watchChanges(refresh) {
  try {
    channel = new BroadcastChannel('book-changed');
    channel.onmessage = event => {
      if (event?.data === 'cleared') window.dispatchEvent(new Event('conversationcleared'));
      refresh();
    };
  } catch {
    // Returning to the tab and tapping “I bought it” still check with the server.
  }
}

export function changed(path, data) {
  const turn = data?.kind && ['/sentences', '/recordings'].includes(path);
  if (path === '/chat' && !data) channel?.postMessage('cleared');
  else if (data?.batch_id || turn || path === '/talk' || path.endsWith('/undo') || path === '/settings') {
    channel?.postMessage(null);
  }
}
