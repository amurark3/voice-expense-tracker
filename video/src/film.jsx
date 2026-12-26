import React from 'react';
import {
  AbsoluteFill,
  Composition,
  Img,
  registerRoot,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
  spring,
} from 'remotion';
import '@fontsource-variable/dm-sans';
import '@fontsource/fraunces/600.css';
import '@fontsource/fraunces/600-italic.css';
import { Chai, Auto, Star, Mic, ink, red, paper, gold } from './art';
import data from '../.work/data.json';
import { starts, captions } from '../script.mjs';
import icon from '../../brand/icon.svg';
import lettering from '../../app/static/lettering.svg';
const { taps, shots, marks, envelope } = data;
const clamp = (v) => Math.max(0, Math.min(1, v));
const ease = (v) => 1 - (1 - clamp(v)) ** 3;
const pop = (s) =>
  spring({ frame: Math.max(0, s * 30), fps: 30, config: { damping: 17, stiffness: 146 } });
const place = (left, top, width, height) => ({ position: 'absolute', left, top, width, height });
const serif = {
  fontFamily: 'Fraunces, Georgia, serif',
  fontWeight: 600,
  letterSpacing: '-.052em',
  lineHeight: 1.02,
};
const center = { display: 'flex', alignItems: 'center', justifyContent: 'center' };
const sans = '"DM Sans Variable",system-ui,sans-serif';
const tag = {
  fontSize: 26,
  fontWeight: 800,
  letterSpacing: 4,
  textTransform: 'uppercase',
  color: red,
};
const chapters = [
  [3.8, 'Bahi Khata', 'Your pocket', 'expense book.'],
  [7.9, '01   /   Choose', 'Pick a', 'language.'],
  [11.75, '02   /   Speak', 'One voice', 'note.'],
  [17.15, '03   /   Saved', 'Two entries.', 'One total.'],
  [22.35, '04   /   Correct', 'Wrong fare?', 'Say it again.'],
  [30.52, '05   /   Updated', 'That’s', '₹140.'],
  [34.9, '06   /   Listen', 'Hear your', 'week.'],
  [46.36, '07   /   Explore', 'A month', 'at a glance.'],
  [51.8, '08   /   Languages', '11 ways to', 'say it.'],
];
function Wave({ t, id, w = 580, h = 95, color = red }) {
  const a = envelope[id],
    p = (t - starts[id]) * 30;
  return (
    <div style={{ ...center, width: w, height: h, gap: w * 0.006 }}>
      {Array.from({ length: 43 }, (_, i) => {
        const v = a[Math.round(p + (i - 21) * 0.67)] ?? 0;
        return (
          <div
            key={i}
            style={{
              background: color,
              width: w * 0.014,
              borderRadius: 20,
              height: Math.max(7, h * (0.08 + v * 0.87) * (0.48 + 0.52 * Math.sin(i * 0.83) ** 2)),
            }}
          />
        );
      })}
    </div>
  );
}
function ScenePaper({ dark = false }) {
  return (
    <AbsoluteFill
      style={{ background: dark ? 'radial-gradient(ellipse at 52% 28%,#b8272f,#89151e)' : paper }}
    >
      <AbsoluteFill
        style={{
          backgroundImage: dark
            ? 'repeating-linear-gradient(25deg,transparent 0 3px,#ffffff07 3px 4px),repeating-linear-gradient(110deg,transparent 0 4px,#00000009 4px 5px)'
            : 'repeating-linear-gradient(0deg,transparent 0 69px,#503e2810 69px 71px)',
        }}
      />
      {dark ? (
        <div
          style={{
            position: 'absolute',
            inset: 28,
            border: '3px dashed #ffeed39c',
            borderRadius: 34,
          }}
        />
      ) : (
        <div style={{ ...place(59, 0, 7, '100%'), borderInline: '2px solid #a11d262d' }} />
      )}
    </AbsoluteFill>
  );
}
function Receipt({ t }) {
  return (
    <div
      style={{
        width: 540,
        height: 650,
        position: 'relative',
        transform: 'rotate(' + (7 + Math.sin(t * 2) * 2) + 'deg)',
        filter: 'drop-shadow(18px 28px 0px #39040e55)',
      }}
    >
      <div
        style={{
          ...place(0, 0, 540, 650),
          background: paper,
          clipPath:
            'polygon(0 0,100% 0,' +
            Array.from(
              { length: 37 },
              (_, i) => ((36 - i) / 36) * 100 + '% ' + (i % 2 ? 97.8 : 100) + '%',
            ).join(',') +
            ')',
          padding: '55px 42px',
          color: ink,
        }}
      >
        <div
          style={{
            ...tag,
            textAlign: 'center',
            borderBottom: '3px dashed #d4bdae',
            paddingBottom: 26,
          }}
        >
          Yesterday
        </div>
        {['Chai', 'Auto'].map((word, i) => (
          <div
            key={word}
            style={{
              ...center,
              height: 148,
              justifyContent: 'space-between',
              borderBottom: '2px solid #dfd3c7',
              fontSize: 48,
              fontWeight: 700,
              opacity: ease((t - 0.18 - i * 0.66) * 3),
              transform: 'translateY(' + 30 * (1 - pop(t - 0.18 - i * 0.66)) + 'px)',
            }}
          >
            <div style={{ width: 145, ...center }}>
              {i ? <Auto t={t} size={145} /> : <Chai t={t} size={106} />}
            </div>
            <div style={{ flex: 1, marginLeft: 14 }}>{word}</div>
            <span style={{ color: red }}>₹ ?</span>
          </div>
        ))}
        <div
          style={{
            ...center,
            justifyContent: 'space-between',
            fontSize: 57,
            marginTop: 42,
            fontWeight: 850,
            opacity: ease((t - 1.5) * 3),
          }}
        >
          Total{' '}
          <span style={{ background: gold, padding: '0 20px', transform: 'rotate(-6deg)' }}>
            ₹ ???
          </span>
        </div>
      </div>
    </div>
  );
}
function Opening({ t, v }) {
  return (
    <>
      <ScenePaper dark />
      <div
        style={{
          ...place(v ? 80 : 155, v ? 167 : 185, v ? 920 : 905),
          color: paper,
          textAlign: v ? 'center' : 'left',
          transform: 'translateY(' + 30 * (1 - pop(t)) + 'px)',
        }}
      >
        <div style={{ ...tag, color: gold, marginBottom: 42, fontSize: v ? 36 : 32 }}>Bahi Khata</div>
        <div style={{ ...serif, fontSize: v ? 134 : 144 }}>
          Where did
          <br />
          the <i style={{ color: gold }}>money</i>
          <br />
          go?
        </div>
      </div>
      <div
        style={{
          ...place(v ? 270 : 1158, v ? 828 : 175, 540),
          transform:
            'translateY(' +
            ((1 - pop(t + 0.03)) * 200 + Math.sin(t * 2) * 9) +
            'px) scale(' +
            (v ? 1.14 : 1) +
            ')',
        }}
      >
        <Receipt t={t} />
        <Star x={-98} y={50} s={85} t={t} />
        <Star x={565} y={400} s={74} t={t} />
        <Star x={-84} y={537} s={45} color={paper} t={t} />
      </div>
    </>
  );
}
function Closing({ t, v }) {
  const p = pop(t - 55.4);
  return (
    <>
      <ScenePaper dark />
      <AbsoluteFill
        style={{
          ...center,
          flexDirection: 'column',
          color: paper,
          transform: 'translateY(' + ((1 - p) * 70 - 30) + 'px) scale(' + (0.89 + p * 0.11) + ')',
          opacity: p,
        }}
      >
        <div style={{ ...center, position: 'relative', width: 820 }}>
          <Img src={lettering} style={{ width: v ? 730 : 680 }} />
          <Star x={-34} y={75} s={73} t={t} />
          <Star x={786} y={23} s={48} t={t} />
        </div>
        <div
          style={{ ...serif, fontSize: v ? 87 : 96, marginTop: 60, opacity: ease((t - 55.85) * 2) }}
        >
          Bol ke <i style={{ color: gold }}>hisaab</i> rakho.
        </div>
        <div
          style={{
            marginTop: 58,
            fontSize: v ? 36 : 31,
            fontWeight: 600,
            letterSpacing: 1,
            color: '#ffe4d5',
            opacity: ease((t - 56.45) * 2),
          }}
        >
          Voice powered by Sarvam AI
        </div>
      </AbsoluteFill>
    </>
  );
}
function screen(t) {
  const frame = (key, ms) => shots[key].findLast(([stamp]) => stamp <= ms)?.[1] ?? shots[key][0][1];
  if (t < 9.85 || t >= 51.8) return 'picker.png';
  if (t < 11) return frame('pick', (t - 9.85) * 1000);
  if (t < 12) return 'empty.png';
  for (const [name, end] of [
    ['add', 26.02],
    ['edit', 37.4],
  ]) {
    if (t >= end) continue;
    const start = starts[name],
      ms = (t - start) * 1000 + marks[name + 'On'];
    const stop = marks[name + 'Off'],
      save = marks[name + 'Saved'];
    if (ms < stop) return frame(name, ms);
    const elapsed = (ms - stop) / 1000;
    if (elapsed < 0.67) return frame(name, stop + (elapsed / 0.67) * (save - stop));
    if (elapsed < 1.13) return frame(name, save + (elapsed - 0.67) * 1000);
    return name + (t < (name === 'add' ? 20.7 : 33.9) ? 'Saved.png' : 'Clean.png');
  }
  if (t < 46.36) return 'summary.png';
  if (t < 49.45) return 'month.png';
  return frame('day', (t - 49.45) * 1000);
}
const tapTimes = {
  pick: 10,
  add: 12.28,
  addStop: 16.51,
  edit: 26.2,
  editStop: 29.8,
  hear: 37.08,
  day: 49.65,
};
function Phone({ t, v, cover }) {
  const w = v ? 546 : 416,
    h = (w * 820) / 390,
    x = v ? 540 : 1400,
    y = v ? (cover ? 1110 : 1006) : 501;
  const zoom = cover ? 1.025 : 1 + 0.035 * Math.sin((t - 4) * 0.9) + 0.022 * Math.sin(t * 0.4);
  const lift = (1 - pop(t - 3.8)) * 300;
  return (
    <>
      <div
        style={{
          ...place(x - (v ? 640 : 491), y - (v ? 640 : 491), v ? 1280 : 982, v ? 1280 : 982),
          background: '#f9db95',
          borderRadius: '50%',
          transform: 'scale(' + (1 + 0.025 * Math.sin(t)) + ')',
        }}
      >
        <div
          style={{
            position: 'absolute',
            inset: 24,
            border: '3px dashed #fff7df',
            borderRadius: '50%',
          }}
        />
      </div>
      <Star x={x - w * 0.81} y={y - 321} t={t} color={red} s={60} />
      <Star x={x + w * 0.68} y={y + 240} t={t} color={red} s={80} />
      <Star x={x + w * 0.7} y={y - 230} t={t} color={paper} s={47} />
      <div
        style={{
          ...place(x - w / 2, y - h / 2, w, h),
          transform:
            'translateY(' +
            lift +
            'px) rotate(' +
            (cover ? 4 : Math.sin(t) * 0.45) +
            'deg) scale(' +
            zoom +
            ')',
          background: paper,
          borderRadius: w * 0.075,
          boxShadow:
            '0 0 0 11px #171522,0 0 0 14px #63544b,0 0 0 17px #161321,22px 32px 38px #58271145',
          overflow: 'hidden',
        }}
      >
        <Img
          src={staticFile(cover ? 'addClean.png' : screen(t))}
          style={{ width: '100%', height: '100%', display: 'block' }}
        />
        {Object.entries(tapTimes).map(([key, s]) => {
          const q = (t - s + 0.18) / 0.58;
          if (q < 0 || q > 1) return null;
          const [a, b] = taps[key],
            r = w * (0.07 + 0.17 * ease(q));
          return (
            <div
              key={key}
              style={{
                ...place(w * a - r / 2, h * b - r / 2, r, r),
                borderRadius: '50%',
                border: '6px solid ' + gold,
                background: '#ffc34455',
                boxShadow: '0 0 0 3px #2b172492',
                opacity: 1 - q * q,
              }}
            />
          );
        })}
      </div>
    </>
  );
}
function Detail({ i, t }) {
  const pair = { ...center, gap: 28, justifyContent: 'flex-start' };
  const id = i === 2 ? 'add' : i === 4 ? 'edit' : i === 6 ? 'reply' : 'choose';
  if (i === 6 && t >= 39.9) {
    const a = ease((t - 39.9) / 0.8),
      b = ease((t - 40.2) / 0.72);
    return (
      <div style={{ width: 688, opacity: a }}>
        <div
          style={{
            ...pair,
            justifyContent: 'space-between',
            fontWeight: 750,
            fontSize: 40,
            marginBottom: 14,
          }}
        >
          <span>Auto · ₹100</span>
          <span>Chai · ₹40</span>
        </div>
        <div style={{ ...pair, gap: 9 }}>
          <div style={{ height: 37, borderRadius: 6, width: 485 * a, background: red }} />
          <div style={{ height: 37, borderRadius: 6, width: 194 * b, background: gold }} />
        </div>
        <div style={{ marginTop: 19 }}>
          <Wave id="reply" t={t} w={684} h={65} />
        </div>
      </div>
    );
  }
  if (i === 0)
    return (
      <div style={pair}>
        <Chai t={t} size={144} />
        <Auto t={t} size={248} />
        <Mic size={128} />
      </div>
    );
  if (i === 1 || i === 8)
    return (
      <div
        style={{
          ...pair,
          width: 770,
          flexWrap: 'wrap',
          fontSize: 46,
          fontWeight: 650,
          gap: '19px 38px',
        }}
      >
        {[
          'हिन्दी',
          'English',
          'বাংলা',
          'मराठी',
          'తెలుగు',
          'தமிழ்',
          'ગુજરાતી',
          'ಕನ್ನಡ',
          'മലയാളം',
          'ਪੰਜਾਬੀ',
          'ଓଡ଼ିଆ',
        ].map((name, k) => (
          <span
            key={k}
            style={{
              color: k === Math.floor(t * 4) % 11 ? red : ink,
              transform: 'translateY(' + -9 * Number(k === Math.floor(t * 4) % 11) + 'px)',
            }}
          >
            {name}
          </span>
        ))}
      </div>
    );
  if (i === 3 || i === 5)
    return (
      <div style={pair}>
        <Chai t={t} size={103} />
        <b style={{ fontSize: 61 }}>₹40</b>
        <span style={{ fontSize: 57, color: red }}>+</span>
        <Auto t={t} size={165} />
        <b style={{ fontSize: 61 }}>₹{i === 3 ? 120 : 100}</b>
      </div>
    );
  if (i === 7)
    return (
      <div style={pair}>
        {(t < 49.7
          ? data.monthBreakdown
          : [
              ['Auto', 100],
              ['Chai', 40],
            ]
        ).map(([label, value], k) => (
          <div
            key={k}
            style={{ borderLeft: '7px solid ' + (k ? red : gold), paddingLeft: 22, width: 310 }}
          >
            <div style={{ fontSize: 33, fontWeight: 600 }}>{label}</div>
            <b style={{ fontSize: 60 }}>₹{value.toLocaleString('en-IN')}</b>
          </div>
        ))}
      </div>
    );
  if (i === 4 && t < 26.35)
    return (
      <div style={pair}>
        <Auto t={t} size={234} />
        <span
          style={{
            fontSize: 69,
            fontWeight: 720,
            textDecoration: 'line-through',
            textDecorationColor: red,
          }}
        >
          ₹120
        </span>
        <strong
          style={{ fontSize: 69, background: gold, padding: '2px 14px', transform: 'rotate(-4deg)' }}
        >
          ₹100
        </strong>
      </div>
    );
  return (
    <div style={{ ...pair, height: 138 }}>
      <Mic size={114} />
      <Wave t={t} id={id} />
    </div>
  );
}
function ShortsCover({ t }) {
  return (
    <>
      <ScenePaper />
      <Phone t={t} v cover />
      <div style={{ ...place(0, 87, 1080), ...center, gap: 21, fontSize: 59, fontWeight: 850, letterSpacing: -3 }}>
        <Img src={icon} style={{ width: 90 }} />
        Bahi Khata
      </div>
      <div style={{ ...place(0, 213, 1080), ...serif, fontSize: 115, textAlign: 'center' }}>
        Track expenses
        <div style={{ fontStyle: 'italic', color: red }}>by voice.</div>
      </div>
      <div style={{ ...place(90, 1030, 220), transform: 'rotate(-12deg)' }}>
        <Chai t={t} size={220} />
      </div>
      <div style={{ ...place(692, 1400, 355), transform: 'rotate(-6deg)' }}>
        <Auto t={t} size={355} />
      </div>
      <div style={{ ...place(0, 1780, 1080), ...tag, fontSize: 37, textAlign: 'center' }}>
        Built with Sarvam AI
      </div>
    </>
  );
}
function Middle({ t, v, cover }) {
  if (v && cover) return <ShortsCover t={t} />;
  const i = Math.max(
    0,
    chapters.findLastIndex(([s]) => s <= t),
  );
  const [s, label, first, second] = chapters[i],
    age = t - s;
  const p = pop(age + 0.04);
  const speak = i === 2 || i === 4 || i === 6;
  const head =
    i === 6 && t >= 39.9
      ? ['Most went', 'on travel.']
      : cover
        ? ['Track expenses', 'by voice.']
        : [first, second];
  return (
    <>
      <ScenePaper />
      <Phone t={t} v={v} cover={cover} />
      {!v && (
        <div
          style={{
            ...place(147, 83, 750),
            ...center,
            justifyContent: 'flex-start',
            gap: 23,
            fontWeight: 800,
            fontSize: 43,
            letterSpacing: -2,
          }}
        >
          <Img src={icon} style={{ width: 82 }} />
          Bahi Khata
        </div>
      )}
      <div
        style={{
          ...place(v ? 58 : 149, v ? 99 : 272, v ? 964 : 900),
          textAlign: v ? 'center' : 'left',
          opacity: ease(age * 5),
          transform: 'translateY(' + (1 - p) * 45 + 'px)',
        }}
      >
        <div style={{ ...tag, fontSize: v ? 33 : 27, marginBottom: v ? 20 : 30 }}>
          {cover ? 'Built with Sarvam AI' : i === 0 ? 'Voice-first bookkeeping' : label}
        </div>
        <div style={{ ...serif, fontSize: v ? 93 : cover ? 103 : 122 }}>
          <div>{head[0]}</div>
          <div
            style={{
              color: red,
              fontStyle: i === 5 ? 'normal' : 'italic',
              fontFamily: i === 5 ? sans : undefined,
              transform: 'translateY(' + (1 - pop(age - 0.065)) * 40 + 'px)',
              opacity: ease((age - 0.05) * 5),
            }}
          >
            {head[1]}
          </div>
        </div>
        {!v && (
          <div
            style={{
              ...place(0, 363, 810, 200),
              ...center,
              justifyContent: 'flex-start',
              opacity: ease((age - 0.2) * 3),
              transform: 'translateX(' + -35 * (1 - pop(age - 0.15)) + 'px)',
            }}
          >
            <Detail i={i} t={t} />
          </div>
        )}
      </div>
      {v && speak && (
        <div style={{ ...place(190, 1650, 700, 53) }}>
          <Wave t={t} id={i === 2 ? 'add' : i === 4 ? 'edit' : 'reply'} w={700} h={53} />
        </div>
      )}
      {!cover && (
        <div
          style={{ ...place(0, undefined, (t / 60) * 100 + '%', 9), bottom: 0, background: red }}
        />
      )}
    </>
  );
}
function Film({ cover = false }) {
  const f = useCurrentFrame(),
    t = f / 30,
    { height, width } = useVideoConfig(),
    v = height > width;
  const cap = captions.find(([s, e]) => t >= s && t < e);
  return (
    <AbsoluteFill style={{ fontFamily: sans, color: ink, overflow: 'hidden', background: paper }}>
      {t < 3.8 ? (
        <Opening t={t} v={v} />
      ) : t < 55.4 ? (
        <Middle t={t} v={v} cover={cover} />
      ) : (
        <Closing t={t} v={v} />
      )}
      {cap && !cover && (
        <div
          style={{
            ...place(v ? 62 : 116, undefined, v ? 956 : t < 3.8 || t > 55.4 ? 1688 : 852),
            bottom: v ? 65 : 84,
            ...center,
            justifyContent: v || t < 3.8 || t > 55.4 ? 'center' : 'flex-start',
          }}
        >
          <div
            style={{
              fontSize: v ? 43 : 37,
              background: ink,
              color: 'white',
              lineHeight: 1.22,
              padding: '13px 24px 16px',
              fontWeight: 580,
              borderRadius: 17,
              letterSpacing: -0.65,
              textAlign: v ? 'center' : 'left',
              textWrap: 'balance',
            }}
          >
            {cap[2]}
          </div>
        </div>
      )}
      {[3.8, 55.4].map(
        (at) =>
          Math.abs(t - at) < 0.39 && (
            <AbsoluteFill
              key={at}
              style={{
                background: gold,
                transform: 'translateX(' + ((t - at) / 0.38) * 128 + '%) skewX(-8deg) scaleX(1.22)',
              }}
            />
          ),
      )}
    </AbsoluteFill>
  );
}
const Root = () => (
  <>
    {['Demo', 'Reel'].map((id, i) => (
      <Composition
        key={id}
        id={id}
        component={Film}
        durationInFrames={1800}
        width={i ? 1080 : 1920}
        height={i ? 1920 : 1080}
        fps={30}
      />
    ))}
  </>
);
registerRoot(Root);
