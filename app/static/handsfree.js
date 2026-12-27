// Choice is local to this visit. Only tap() can arm the microphone.
export function createHandsFree({ open, drop, finish, quiet }) {
  let enabled = false, phase = 'off', timer, loud = 0;

  function enter(next) {
    clearTimeout(timer);
    loud = 0;
    phase = next;
  }

  function cancel() {
    if (phase === 'off' || phase === 'interrupting') return;
    enter('off');
    drop();
  }

  function choose(on) {
    enabled = on;
    if (!enabled) cancel();
  }

  function tap() {
    if (!enabled) return;
    enter('opening');
  }

  function listening() {
    if (phase !== 'opening') return;
    enter('listening');
    timer = setTimeout(cancel, 6000);
  }

  function sent() {
    if (phase === 'off') return;
    enter('waiting');
    // A connection that hangs must not keep the device indefinitely.
    timer = setTimeout(cancel, 45000);
  }

  function answer() {
    if (phase === 'off') return;
    enter('speaking');
    timer = setTimeout(cancel, 60000);
  }

  function ended() {
    if (phase !== 'speaking') return;
    enter('opening');
    open();
  }

  function level(value) {
    if (phase !== 'listening' && phase !== 'speaking') return;
    loud = value > (phase === 'speaking' ? 0.30 : 0.09) ? loud + 1 : 0;
    if (loud < 3) return;
    if (phase === 'speaking') {
      enter('interrupting');
      quiet();
      enter('opening');
      open();
    } else {
      clearTimeout(timer);
      timer = setTimeout(() => { sent(); finish(); }, 1300);
    }
  }

  return { choose, tap, listening, level, cancel, sent, answer, ended, active: () => phase !== 'off' };
}
