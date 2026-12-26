import { bundle } from '@remotion/bundler';
import { renderMedia, renderStill, selectComposition } from '@remotion/renderer';
import { chromium } from 'playwright';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { starts, captions } from './script.mjs';
const work = 'video/.work/',
  pub = 'video/public/',
  youtube = 'output/social/2026-12-26/01-youtube-demo/',
  xDemo = 'output/social/2026-12-26/02-x-demo/';
for (const dir of [work, youtube, xDemo]) mkdirSync(dir, { recursive: true });
if (!existsSync(pub + 'capture.json'))
  throw Error('Run npm run capture-demo first. See video/README.md.');
const ff = (...args) => execFileSync('ffmpeg', ['-nostdin', '-loglevel', 'error', '-y', ...args]);
const envelope = {};
const args = [],
  fx = [],
  names = [];
for (const [key, sec] of Object.entries(starts)) {
  const file = pub + key + '.mp3',
    n = names.length;
  const raw = ff('-i', file, '-ar', '6000', '-ac', '1', '-f', 'f32le', 'pipe:1');
  const samples = new Float32Array(raw.buffer, raw.byteOffset, raw.byteLength / 4);
  const next = Object.values(starts)[n + 1] ?? 60;
  if (sec + samples.length / 6000 > next)
    throw Error('Adjust voice timing for ' + key + ' in video/script.mjs');
  envelope[key] = Array.from({ length: Math.ceil(samples.length / 200) }, (_, i) => {
    const power = samples.slice(i * 200, i * 200 + 200).reduce((s, v) => s + v * v, 0);
    return Math.min(1, Math.round(Math.sqrt(power / 200) * 530) / 100);
  });
  args.push('-i', file);
  fx.push(
    '[' +
      n +
      ':a]loudnorm=I=-17:TP=-2:LRA=8,aresample=48000,adelay=' +
      Math.round(sec * 1000) +
      ':all=1[a' +
      n +
      ']',
  );
  names.push('[a' + n + ']');
}
// Short tactile clicks on real taps and the two save confirmations.
const taps = [10, 12.28, 16.51, 17.24, 26.2, 29.8, 30.67, 37.08, 46.45, 49.65];
const clicks = Buffer.alloc(60 * 48000 * 2);
for (const sec of taps) {
  const saved = [17.24, 30.67].includes(sec);
  for (let i = 0; i < 12000; i++) {
    const t = i / 48000;
    const v = saved
      ? Math.exp(-24 * t) * Math.sin(2 * Math.PI * 990 * t)
      : Math.exp(-95 * t) * Math.sin(2 * Math.PI * (610 - 4500 * t) * t);
    clicks.writeInt16LE(
      Math.round(3200 * v * Math.min(1, i / 40)),
      (Math.round(sec * 48000) + i) * 2,
    );
  }
}
writeFileSync(work + 'clicks.raw', clicks);
ff(
  ...args,
  '-f',
  's16le',
  '-ar',
  '48000',
  '-ac',
  '1',
  '-i',
  work + 'clicks.raw',
  '-filter_complex',
  fx.join(';') +
    ';' +
    names.join('') +
    '[' +
    names.length +
    ':a]amix=inputs=' +
    (names.length + 1) +
    ':normalize=0,alimiter=limit=0.94:level=0,apad,atrim=duration=60[mix]',
  '-map',
  '[mix]',
  '-ar',
  '48000',
  work + 'mix.wav',
);
const stamp = (s) => new Date(Math.round(s * 1000)).toISOString().slice(11, 23).replace('.', ',');
writeFileSync(
  youtube + 'bahi-khata-en.srt',
  captions
    .map(([a, b, line], i) => [i + 1, stamp(a) + ' --> ' + stamp(b), line, ''].join('\n'))
    .join('\n'),
);
writeFileSync(
  work + 'data.json',
  JSON.stringify({ envelope, ...JSON.parse(readFileSync(pub + 'capture.json')) }),
);
const serveUrl = await bundle({ entryPoint: resolve('video/src/film.jsx'), publicDir: resolve(pub) });
const executable = chromium.executablePath();
const shell = executable.replace(
  /chromium-(\d+).*/,
  'chromium_headless_shell-$1/chrome-headless-shell-mac-arm64/chrome-headless-shell',
);
const common = {
  serveUrl,
  browserExecutable: existsSync(shell) ? shell : executable,
  logLevel: 'error',
};
const mode = process.argv[2] || 'all';
for (const id of ['Demo', 'Reel']) {
  if (mode === 'portrait' && id === 'Demo') continue;
  if ((mode === 'demo' && id === 'Reel') || (mode === 'reel' && id === 'Demo')) continue;
  const out = (id === 'Reel' ? xDemo : youtube) + 'bahi-khata-';
  const composition = await selectComposition({ ...common, id });
  const opts = { ...common, composition };
  await renderStill({
    ...opts,
    frame: 175,
    scale: id === 'Reel' ? 2 : 1,
    output: out + (id === 'Reel' ? 'thumbnail-portrait.png' : 'thumbnail.png'),
    imageFormat: 'png',
    composition: { ...composition, props: { ...composition.props, cover: true } },
  });
  if (mode === 'portrait') continue;
  if (mode === 'preview') {
    for (const sec of [2, 5.8, 9, 14, 20, 24, 28, 33, 39, 42, 48, 53, 57.5]) {
      await renderStill({
        ...opts,
        frame: Math.round(sec * 30),
        scale: 0.35,
        output: work + id + String(Math.round(sec)).padStart(2, '0') + '.jpg',
        imageFormat: 'jpeg',
      });
    }
    continue;
  }
  let last = -1;
  const movie = work + id + '.mp4';
  await renderMedia({
    ...opts,
    codec: 'h264',
    crf: 16,
    concurrency: 5,
    muted: true,
    outputLocation: movie,
    onProgress: ({ progress }) => {
      const p = Math.floor(progress * 10);
      if (p > last) {
        last = p;
        console.log(id, p * 10 + '%');
      }
    },
  });
  ff(
    '-i',
    movie,
    '-i',
    work + 'mix.wav',
    '-map',
    '0:v',
    '-map',
    '1:a',
    '-c:v',
    'copy',
    '-af',
    'apad=whole_dur=60',
    '-c:a',
    'aac',
    '-aac_coder',
    'fast',
    '-b:a',
    '128k',
    '-movflags',
    '+faststart',
    out + id.toLowerCase() + '.mp4',
  );
}
