import React from 'react';
export const ink = '#1c2244',
  red = '#a11d26',
  gold = '#ffc13c',
  paper = '#fff9ed';
export function Chai({ t, size = 170 }) {
  return (
    <svg
      width={size}
      viewBox="0 0 160 190"
      fill="none"
      stroke={ink}
      strokeWidth="5.5"
      strokeLinejoin="round"
      strokeLinecap="round"
    >
      <ellipse cx="81" cy="169" rx="53" ry="7" fill={ink} opacity=".13" stroke="none" />
      {[53, 81, 108].map((x, i) => (
        <path
          key={i}
          d="M0 41C17 24 -12 23 1 4"
          transform={'translate(' + x + ' ' + (4 + 5 * Math.sin(t * 5 + i)) + ')'}
          stroke={red}
        />
      ))}
      <path fill="#fffdf5" d="M26 58L47 163Q80 175 113 163L134 58Z" />
      <path fill="#c15d25" stroke="none" d="M36 81L51 155Q80 166 109 155L124 81Z" />
      <path fill="#f6a64b" d="M36 81Q79 93 124 81Q80 69 36 81Z" strokeWidth="3" />
      <path d="M51 96L61 144M77 101L78 148M108 97L100 145" strokeWidth="6" stroke="#ffcb75" />
      <ellipse fill="white" cx="80" cy="58" rx="54" ry="9" />
      <path d="M26 58L47 163Q80 175 113 163L134 58" />
    </svg>
  );
}
export function Auto({ t, size = 280 }) {
  return (
    <svg
      width={size}
      viewBox="0 0 310 200"
      fill="none"
      stroke={ink}
      strokeWidth="6"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <ellipse cx="165" cy="182" rx="129" ry="7" fill={ink} opacity=".13" stroke="none" />
      <path
        d="M14 100h19M5 120h22M17 140h18"
        stroke={red}
        transform={'translate(' + 5 * Math.sin(t * 8) + ' 0)'}
      />
      <g transform={'translate(0 ' + Math.sin(t * 12) * 1.7 + ')'}>
        <path
          d="M51 60L64 33Q69 22 88 21L198 21Q223 21 233 42L256 96L265 150L54 150Z"
          fill="#16826c"
        />
        <path d="M51 99V51Q51 19 85 19H201Q222 19 231 38L256 98Z" fill={gold} />
        <path d="M50 54Q50 18 82 18H207Q228 18 233 42H54Z" fill={ink} />
        <path d="M70 59h42v27H70zM193 54h28l14 33h-42Z" fill="#cceded" />
        <path d="M127 54H177L181 129H127Z" fill={paper} />
        <path d="M125 101h23v15h-23zM206 145l15-40-13-5" fill={ink} />
        <path d="M52 110h14v15H52Z" fill={red} />
        <path d="M259 100l9 21h-17q-12-16 8-21Z" fill={paper} />
        <path d="M217 149q24-36 60-7" stroke={gold} strokeWidth="11" />
      </g>
      {[90, 249].map((x) => (
        <g key={x}>
          <circle cx={x} cy="156" r="24" fill={ink} />
          <circle cx={x} cy="156" r="12" fill={paper} />
        </g>
      ))}
    </svg>
  );
}
export function Star({ x, y, s, color = gold, t }) {
  return (
    <svg
      style={{
        position: 'absolute',
        left: x,
        top: y,
        transform:
          'rotate(' +
          12 * Math.sin(t * 3 + x) +
          'deg) scale(' +
          (1 + 0.15 * Math.sin(t * 4 + y)) +
          ')',
      }}
      width={s}
      height={s}
      viewBox="-50 -50 100 100"
    >
      <path d="M0-50Q5-4 48 0Q4 4 0 50Q-5 4-48 0Q-4-5 0-50" fill={color} />
    </svg>
  );
}
export function Mic({ size = 108 }) {
  return (
    <svg width={size} viewBox="0 0 120 120" stroke={paper} fill="none">
      <circle cx="60" cy="60" r="59" stroke="none" fill={red} />
      <circle cx="60" cy="60" r="51" strokeDasharray="7 5" strokeWidth="2.5" />
      <g strokeWidth="6" strokeLinecap="round">
        <rect x="49" y="30" width="22" height="39" rx="11" />
        <path d="M36 56a24 24 0 0 0 48 0M60 80v12M48 92h24" />
      </g>
    </svg>
  );
}
