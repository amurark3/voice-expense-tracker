// The page owns the wait. Closing the sheet stops polling immediately.
async function request(path, body, signal, method = 'POST') {
  const reply = await fetch(path, {
    method, signal, body, headers: typeof body === 'string' ? { 'Content-Type': 'application/json' } : {},
  });
  const response = await reply.json();
  if (!response.success) throw Object.assign(new Error(), { code: response.error?.code });
  return response.data;
}

const limit = 2 * 1024 * 1024;

// Large camera shots can exceed the app-wide upload limit. Resize locally and release the bitmap.
async function smaller(file) {
  if (file.size <= limit) return file;
  if (file.size > 10 * limit || !['image/jpeg', 'image/png'].includes(file.type)) return null;
  const image = await createImageBitmap(file);
  try {
    const canvas = document.createElement('canvas');
    const scale = Math.min(1, 2000 / Math.max(image.width, image.height));
    canvas.width = Math.round(scale * image.width);
    canvas.height = Math.round(scale * image.height);
    const context = canvas.getContext('2d');
    context.fillStyle = 'white';
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    return await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.84));
  } finally {
    image.close();
  }
}

export const readBill = (file, controller) => readDocument('/api/bills', file, controller, true);

export async function readDocument(base, file, controller, photo = false, card = false) {
  const suffix = card ? '?card=true' : '';
  const { signal } = controller;
  let timer = setTimeout(() => controller.abort(), 120000);
  let cancel;
  try {
    const body = photo ? await smaller(file) : file;
    if (photo && (!body || body.size > limit)) return { reason: 'bill_format' };
    if (signal.aborted) throw new Error();
    const draft = await request(base + suffix, body, signal);
    if (!draft.job) return draft;
    clearTimeout(timer);
    timer = setTimeout(() => controller.abort(), photo ? 120000 : 300000);
    const path = base + '/' + encodeURIComponent(draft.job);
    cancel = () => {
      request(path, undefined, undefined, 'DELETE').catch(() => {});
    };
    signal.addEventListener('abort', cancel, { once: true });
    let failures = 0;
    for (;;) {
      if (signal.aborted) throw new Error();
      try {
        const result = await request(path + suffix, undefined, signal);
        if (!result.waiting) return result;
        failures = 0;
      } catch (error) {
        // Only repeat a poll whose reply never arrived. Respect explicit API refusals.
        if (signal.aborted || error.code || ++failures > 2) throw error;
      }
      await new Promise(resolve => setTimeout(resolve, 3000));
    }
  } finally {
    clearTimeout(timer);
    if (cancel) signal.removeEventListener('abort', cancel);
  }
}

export const saveBill = fields => saveDocument('/api/bills', fields);

export async function saveDocument(base, fields) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15000);
  try {
    return await request(base + '/save', JSON.stringify(fields), controller.signal);
  } finally {
    clearTimeout(timer);
  }
}
