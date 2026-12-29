// What moves on Home moves only while it can be seen.
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const TURN = 600; // milliseconds a number takes to its new value

/** Starts everything inside a part of the page from the beginning, except what goes round and round. */
export function replay(part) {
  for (const animation of part.getAnimations({ subtree: true })) {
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

/** A number that glides to its new value: show(value) is told every step, and the last one is exact. */
export function gliding(start, show) {
  let now = start;
  let turn = 0;
  show(now);
  return (goal) => {
    const mine = ++turn;
    const from = now;
    const began = performance.now();
    const step = (time) => {
      if (mine !== turn) return;
      const part = calm() ? 1 : Math.min(1, Math.max(0, time - began) / TURN);
      now = part === 1 ? goal : from + (goal - from) * (1 - (1 - part) ** 3);
      show(now);
      if (part < 1) requestAnimationFrame(step);
    };
    step(began);
  };
}
