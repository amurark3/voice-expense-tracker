// The pictures on Home play again and again while they can be seen, until someone stops them.
const KEY = 'home_still';
export const isStill = () => { try { return localStorage.getItem(KEY) === 'yes'; } catch { return false; } };

/** Starts everything inside a picture from the beginning, except the round it goes in. */
export function replay(picture) {
  for (const animation of picture.getAnimations({ subtree: true })) {
    if (animation.effect.getComputedTiming().iterations !== Infinity) animation.currentTime = 0;
  }
}

/** Plays only what is in sight. Returns how to stop watching. */
export function watch(root) {
  const sight = new IntersectionObserver((entries) => {
    for (const { isIntersecting, target } of entries) target.classList.toggle('seen', isIntersecting);
  }, { threshold: 0.2 });
  root.querySelectorAll('.scene').forEach((scene) => sight.observe(scene));
  return () => sight.disconnect();
}

/** changed(picture) is told each time a picture starts over. */
export function repeat(root, changed) {
  root.addEventListener('animationiteration', ({ animationName, target }) => {
    if (animationName !== 'home-again') return;
    changed(target);
    replay(target);
  });
}

export function setStill(root, still) {
  root.classList.toggle('still', still);
  try { localStorage.setItem(KEY, still ? 'yes' : 'no'); } catch { /* Only this visit remembers it. */ }
}
