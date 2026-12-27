// One audio element for everything spoken. iPhones only let it play later if a tap has used it before.
const SILENCE = 'data:audio/wav;base64,UklGRjQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YRAAAACAgICAgICAgICAgICAgICA';

export function createPlayer(onChange, onEnded) {
  const audio = new Audio();
  let url = null;
  let unlocked = false;
  let speaking = false;

  const setSpeaking = (now) => {
    if (speaking === now) return;
    speaking = now;
    onChange(now);
  };
  // "pause" arrives a moment late, when something new may already be playing.
  for (const name of ['pause', 'ended', 'error']) {
    audio.addEventListener(name, () => { if (audio.paused || audio.ended || audio.error) setSpeaking(false); });
  }

  audio.addEventListener('ended', () => { if (audio.ended) onEnded?.(); });

  function stop() {
    audio.pause();
    setSpeaking(false);
  }

  /** Call inside a tap. */
  function unlock() {
    if (unlocked) return;
    unlocked = true;
    audio.src = SILENCE;
    audio.play().catch(() => { unlocked = false; });
  }

  /** Resolves to whether the phone let it play. */
  async function play(sound) {
    if (url) URL.revokeObjectURL(url);
    url = URL.createObjectURL(sound);
    audio.src = url;
    try {
      await audio.play();
      setSpeaking(!audio.paused);
      return true;
    } catch {
      return false;
    }
  }

  return { play, stop, unlock };
}
