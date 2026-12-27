// One recording at a time. The microphone is let go after each, so the phone's light goes off.
import { soundMode } from './device.js';

export const LONGEST_SECONDS = 28;
const BITS_PER_SECOND = 64000;
const STOP_PATIENCE = 3000;
const LOUD = 0.25; // the loudness that fills the level completely
// AAC in MP4 and Opus in WebM are the two forms Sarvam was seen to accept.
const FORMATS = ['audio/mp4;codecs=mp4a.40.2', 'audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'];

export class NoMicrophone extends Error {}

const REFUSALS = ['NotAllowedError', 'NotFoundError', 'SecurityError'];

async function openMicrophone() {
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new NoMicrophone();
  soundMode('play-and-record');
  try {
    return await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  } catch (error) {
    soundMode('playback');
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
  let active = null, held = null;

  function release(recording) {
    clearInterval(recording.clock);
    clearTimeout(recording.deadline);
    recording.stopLevel?.();
    recording.context?.close().catch(() => {});
    recording.stream.getTracks().forEach((track) => track.stop());
    soundMode('playback');
    if (active === recording) active = null;
  }

  function resume() {
    if (!held) throw new NoMicrophone();
    const next = held;
    held = null;
    next.stopLevel?.();
    const recording = { stream: next.stream, context: next.context, chunks: [], startedAt: 0, finished: null };
    try {
      if (document.hidden || next.stream.active === false) throw new Error('closed');
      begin(recording);
      chime(next.context);
    } catch (error) {
      release(recording);
      throw error;
    }
  }

  async function start(again = false) {
    if (again) return resume(); // never ask for access without a tap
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
      if (recording.over) return;
      const wanted = recording.finished;
      recording.over = true;
      if (wanted && recording.keep && !document.hidden) {
        clearInterval(recording.clock);
        clearTimeout(recording.deadline);
        held = recording;
        active = null;
      } else release(recording);
      // The server and Sarvam want the plain type, without "codecs".
      const type = (media.mimeType || mimeType || 'audio/mp4').split(';')[0];
      if (wanted) wanted(new Blob(chunks, { type }));
      else onLost();
    });
    media.start();
    recording.startedAt = performance.now();
    active = recording;
    try {
      context?.resume().catch(() => {});
      recording.stopLevel = context && watchLevel(context, stream, onLevel);
    } catch {
      // The ring of stitches still shows that it is listening.
    }
    // Two clocks, because the limit must hold even if one is held up.
    recording.deadline = setTimeout(() => expire(recording), LONGEST_SECONDS * 1000);
    recording.clock = setInterval(() => {
      const seconds = Math.floor((performance.now() - recording.startedAt) / 1000);
      onSecond(Math.min(seconds, LONGEST_SECONDS));
      if (seconds >= LONGEST_SECONDS) expire(recording);
    }, 100);
  }

  /** The microphone closes at the limit, whatever the screen makes of it. */
  function expire(recording) {
    if (recording.over || recording.finished) return;
    onFull();
    if (recording.finished) return;
    drop();
    onLost();
  }

  /** Resolves to { audio, seconds }, or null when there is no recording or the browser never hands it over. */
  function stop(keep = false) {
    const recording = active;
    if (!recording || recording.finished) return Promise.resolve(null);
    recording.keep = keep;
    const seconds = (performance.now() - recording.startedAt) / 1000;
    return new Promise((resolve) => {
      const patience = setTimeout(() => {
        recording.over = true;
        release(recording);
        resolve(null);
      }, STOP_PATIENCE);
      recording.finished = (audio) => {
        clearTimeout(patience);
        resolve({ audio, seconds });
      };
      recording.giveUp = () => {
        clearTimeout(patience);
        resolve(null);
      };
      recording.media.stop();
    });
  }

  function drop() {
    if (held) {
      release(held);
      held = null;
    }
    const recording = active;
    if (!recording) return;
    recording.over = true;
    recording.giveUp?.();
    release(recording);
    if (recording.media.state !== 'inactive') recording.media.stop();
  }

  return { start, stop, drop };
}

// A brief, low-volume cue through the context unlocked on the original tap.
function chime(context) {
  if (!context?.createOscillator) return;
  const tone = context.createOscillator();
  const gain = context.createGain();
  tone.frequency.value = 740;
  gain.gain.setValueAtTime(0.055, context.currentTime);
  gain.gain.exponentialRampToValueAtTime(0.001, context.currentTime + 0.09);
  tone.connect(gain).connect(context.destination);
  tone.start();
  tone.stop(context.currentTime + 0.1);
}
