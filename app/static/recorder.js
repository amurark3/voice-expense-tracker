// One recording at a time. The microphone is let go after each, so the phone's light goes off.
export const LONGEST_SECONDS = 28;
const BITS_PER_SECOND = 64000;
const LOUD = 0.25; // the loudness that fills the level completely
// AAC in MP4 and Opus in WebM are the two forms Sarvam was seen to accept.
const FORMATS = ['audio/mp4;codecs=mp4a.40.2', 'audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'];

export class NoMicrophone extends Error {}

const REFUSALS = ['NotAllowedError', 'NotFoundError', 'SecurityError'];

async function openMicrophone() {
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new NoMicrophone();
  try {
    return await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  } catch (error) {
    throw REFUSALS.includes(error.name) ? new NoMicrophone() : error;
  }
}

/** Reports how loud it is, 0 to 1. Recording goes on without it if the browser refuses. */
function watchLevel(context, stream, onLevel) {
  const meter = context.createAnalyser();
  meter.fftSize = 512;
  context.createMediaStreamSource(stream).connect(meter);
  const samples = new Uint8Array(meter.fftSize);
  let frame = 0;
  const look = () => {
    meter.getByteTimeDomainData(samples);
    const power = samples.reduce((sum, sample) => sum + ((sample - 128) / 128) ** 2, 0) / samples.length;
    onLevel(Math.min(1, Math.sqrt(power) / LOUD));
    frame = requestAnimationFrame(look);
  };
  look();
  return () => cancelAnimationFrame(frame);
}

export function createRecorder({ onLevel, onSecond, onFull, onLost }) {
  let active = null;

  function release(recording) {
    clearInterval(recording.clock);
    recording.stopLevel?.();
    recording.context?.close().catch(() => {});
    recording.stream.getTracks().forEach((track) => track.stop());
    if (active === recording) active = null;
  }

  async function start() {
    // Made before the wait for permission: iPhones only allow it inside the tap.
    const context = window.AudioContext ? new AudioContext() : null;
    let stream;
    try {
      stream = await openMicrophone();
    } catch (error) {
      context?.close().catch(() => {});
      throw error;
    }
    const recording = { stream, context, chunks: [], startedAt: 0, finished: null };
    try {
      if (document.hidden) throw new Error('hidden');
      begin(recording);
    } catch (error) {
      release(recording);
      throw error;
    }
  }

  function begin(recording) {
    const { stream, context, chunks } = recording;
    const mimeType = FORMATS.find((format) => MediaRecorder.isTypeSupported(format));
    const media = new MediaRecorder(stream, { mimeType, audioBitsPerSecond: BITS_PER_SECOND });
    recording.media = media;
    media.addEventListener('dataavailable', (event) => chunks.push(event.data));
    media.addEventListener('stop', () => {
      const wanted = recording.finished;
      release(recording);
      // The server and Sarvam want the plain type, without "codecs".
      const type = (media.mimeType || mimeType || 'audio/mp4').split(';')[0];
      if (wanted) wanted(new Blob(chunks, { type }));
      else if (!recording.dropped) onLost();
    });
    media.start();
    recording.startedAt = performance.now();
    active = recording;
    if (context) {
      context.resume().catch(() => {});
      recording.stopLevel = watchLevel(context, stream, onLevel);
    }
    recording.clock = setInterval(() => {
      const seconds = Math.floor((performance.now() - recording.startedAt) / 1000);
      onSecond(Math.min(seconds, LONGEST_SECONDS));
      if (seconds >= LONGEST_SECONDS) {
        clearInterval(recording.clock);
        onFull();
      }
    }, 100);
  }

  /** Resolves to { audio, seconds }, or null when nothing is being recorded. */
  function stop() {
    const recording = active;
    if (!recording || recording.finished) return Promise.resolve(null);
    const seconds = (performance.now() - recording.startedAt) / 1000;
    return new Promise((resolve) => {
      recording.finished = (audio) => resolve({ audio, seconds });
      recording.media.stop();
    });
  }

  function drop() {
    if (!active) return;
    active.dropped = true;
    active.media.stop();
    release(active);
  }

  return { start, stop, drop };
}
