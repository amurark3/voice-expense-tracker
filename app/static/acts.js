// Undo and cancel: one at a time. They never touch a recording that has begun meanwhile.
/** onFailed(code, again) with what tries it once more; onOver() after each, however it went. */
export function createActs({ onFailed, onOver }) {
  let acting = false;

  async function act(job, again) {
    if (acting) return;
    acting = true;
    try {
      await job();
    } catch (error) {
      onFailed(error.code ?? 'unavailable', again);
    } finally {
      acting = false;
      onOver();
    }
  }

  return { act, isBusy: () => acting };
}
