// Two windows can be visible together. Send only a tap to refresh, never any of the book.
let channel = null;

export function watchChanges(refresh) {
  try {
    channel = new BroadcastChannel('book-changed');
    channel.onmessage = refresh;
  } catch {
    // Returning to the tab and tapping “I bought it” still check with the server.
  }
}

export function changed(path, data) {
  if (data?.batch_id || path.endsWith('/undo') || path === '/settings') channel?.postMessage(null);
}
