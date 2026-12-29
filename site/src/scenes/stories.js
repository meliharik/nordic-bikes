import { $, MONTH, calm, clamp, mix, out, num } from '../lib.js';
import { pair, columns } from './common.js';

const hh = h => `${h % 24}:00`,
  minus = v => `${v < 0 ? '−' : '+'}${num(Math.abs(v))}%`;

/** Which rides disappeared, by distance. */
export const left = columns('left', D => {
  const L = D.left,
    km = v => num(v, v % 1 ? ((v * 10) % 1 ? 2 : 1) : 0);
  return {
    v: L.map(b => b[2]),
    mark: [0],
    say: minus,
    text: 'Change in rides from 2019 to 2023, by length of the way',
    names: n =>
      L.map(([a, b], i) =>
        i === 0
          ? n
            ? '<0.8'
            : 'under\n0.75 km'
          : i === L.length - 1
            ? n
              ? '>5'
              : 'over\n5 km'
            : n
              ? num((a + b) / 2, 1)
              : `${km(a)} to\n${km(b)} km`,
      ),
    read: i =>
      `<b>${i === 0 ? 'Under 0.75' : i === L.length - 1 ? 'Over 5' : `${km(L[i][0])} to ${km(L[i][1])}`} km</b><br>${num(-L[i][2])}% fewer rides in 2023 than in 2019`,
  };
});

/** Workday rides of 2023 compared with 2019, hour by hour. */
export const morning = columns('morning', D => {
  const xs = [...Array(18)].map((_, i) => i + 5),
    v = xs.map(h => D.leftday[h]);
  return {
    v,
    mark: [1, 2, 3],
    tell: [1],
    label: false,
    say: minus,
    step: 10,
    text: 'Workday rides in 2023 compared with 2019, by hour',
    names: n => xs.map((h, i) => (i % (n ? 4 : 2) === 1 ? hh(h) : '')),
    read: i => `<b>${hh(xs[i])} to ${hh(xs[i] + 1)}</b><br>${num(-v[i])}% fewer rides than in 2019`,
  };
});

/** What an hour of steady rain does to different moments of the week. */
export const rain = columns('rain', (D, S) => {
  const R = D.rain,
    N = ['Morning\ncommute', 'Workday\nnoon', 'Afternoon\ncommute', 'Workday\nevening', 'Weekend\nafternoon'],
    F = ['Morn.', 'Noon', 'Aft.', 'Even.', 'Wkend'];
  return {
    v: R.map(r => r[2]),
    range: R.map(r => [r[4], r[5]]),
    mark: [0],
    say: minus,
    step: 10,
    text: S.narrow
      ? 'Rides lost in an hour of steady rain'
      : 'Rides lost in an hour of steady rain. The thin line is the likely range',
    names: n => (n ? F : N),
    read: i =>
      `<b>${N[i].replace('\n', ' ')}</b><br>light rain ${minus(R[i][1])}<br>steady rain ${minus(R[i][2])}, likely ${num(-R[i][5])} to ${num(-R[i][4])}<br>heavy rain ${minus(R[i][3])}`,
  };
});

/** The first and the last day of a week that is counted from New Year on. */
const day = k =>
  [0, 6]
    .map(d => new Date(Date.UTC(2025, 0, 1 + 7 * k + d)))
    .map(d => `${d.getUTCDate()} ${MONTH[d.getUTCMonth()]}`)
    .join(' to ');

/** Workday rides from week to week at the end of summer, when the university starts. */
export const term = columns('term', D => {
  const [w, v] = D.term,
    hi = v.indexOf(Math.max(...v));
  return {
    v,
    mark: [hi],
    label: false,
    say: q => num(q),
    text: 'Workday rides, week by week. Early August is 100',
    names: () => w.map(k => ({ 27: 'July', 31: 'August', 36: 'September' })[k] || ''),
    read: i => `<b>${day(w[i])}</b><br>${num(v[i])} rides for every 100 in early August`,
  };
});

/** The time limit of the pass, read from how long rides last. */
export const limit = pair('limit', D => {
  const [a, b] = Object.keys(D.limit),
    P = k => D.limit[k].slice(0, 70).map((v, i) => [i + 0.5, v]),
    l = D.limitat;
  return {
    x: [0, 70],
    unit: '%',
    text: 'Share of rides that last this many minutes',
    cuts: [30, 60],
    xt: [
      [0, '0'],
      [15, '15 min'],
      [30, '30 min'],
      [45, '45 min'],
      [60, '60 min'],
    ],
    fill: false,
    legend: true,
    lines: [
      { name: a, p: P(a) },
      { name: b, p: P(b) },
    ],
    read: (p, q) =>
      `<b>${Math.floor(p[0])} to ${Math.ceil(p[0])} minutes</b><br>${a}: ${num(p[1], 2)}% of the rides<br>${b}: ${num(q[1], 2)}%`,
  };
});

/** Rides that start or end at a metro or train station. */
export const rail = pair('rail', D => {
  const xs = [...Array(20)].map((_, i) => i + 4),
    P = k => xs.map(h => [h, D.rail[k][h % 24]]);
  return {
    x: [4, 23],
    y: [0, 56],
    yt: [
      [0, '0'],
      [10, '10'],
      [20, '20'],
      [30, '30'],
      [40, '40'],
      [50, '50'],
    ],
    unit: '%',
    text: 'Workday rides that touch a station',
    fill: false,
    xt: [6, 9, 12, 15, 18, 21].map(h => [h, hh(h)]),
    legend: true,
    lines: [
      { name: 'Start at a station', p: P('from') },
      { name: 'End at a station', p: P('to') },
    ],
    read: (p, q) =>
      `<b>${hh(p[0])} to ${hh(p[0] + 1)}</b><br>${num(q[1])}% end at a station<br>${num(p[1])}% start at one`,
  };
});

/** Two days without metro and trams. */
export const strike = pair('strike', D => {
  const xs = [...Array(20)].map((_, i) => i + 4),
    P = k => xs.map(h => [h, D.strike[k][h % 24]]);
  return {
    x: [4, 23],
    text: 'Rides in each hour, average of the two days',
    xt: [6, 9, 12, 15, 18, 21].map(h => [h, hh(h)]),
    legend: true,
    lines: [
      { name: 'Normal workday', p: P('normal') },
      { name: 'Without metro', p: P('special') },
    ],
    read: (p, q) => `<b>${hh(p[0])} to ${hh(p[0] + 1)}</b><br>strike ${num(q[1])} rides<br>normal ${num(p[1])} rides`,
  };
});

/** How fast people ride at each hour. */
export const speed = pair('speed', D => {
  const xs = [...Array(20)].map((_, i) => i + 4),
    P = k => xs.map(h => [h, D.speed[k][h % 24]]);
  return {
    x: [4, 23],
    y: [10.8, 14],
    yt: [
      [11, '11 km/h'],
      [12, '12'],
      [13, '13'],
      [14, '14'],
    ],
    text: 'Speed of a typical ride, by hour',
    fill: false,
    xt: [6, 9, 12, 15, 18, 21].map(h => [h, hh(h)]),
    legend: true,
    lines: [
      { name: 'Weekend', p: P('weekend') },
      { name: 'Workday', p: P('workday') },
    ],
    read: (p, q) =>
      `<b>${hh(p[0])} to ${hh(p[0] + 1)}</b><br>Workday ${num(q[1], 1)} km/h<br>Weekend ${num(p[1], 1)} km/h`,
  };
});

/** Evenings that the bikes noticed: a stand that is quiet on every other day is suddenly full. */
export function diary(S, D) {
  const el = $('#diary'),
    T = S.stands,
    HOLD = 7600,
    Q = D.diary.map(([k, from, way, st, n, u]) => ({
      k,
      st: st.map(i => T[i]),
      n,
      u,
      way,
      h0: +from.slice(11, 13),
      ...D.diarytext[k],
    })),
    top = Q.map(q => Math.max(...q.n));
  let i = 0,
    t0 = 0,
    first = true;
  const area = () => {
    const q = S.room(el),
      h = S.narrow ? 96 : Math.min(210, q.h * 0.32);
    return {
      map: { ...q, y: q.y + (S.narrow ? 26 : 74), h: q.h - h - (S.narrow ? 52 : 128) },
      x: q.x + (S.narrow ? 6 : 0),
      y: q.y + q.h - h - (S.narrow ? 6 : 22),
      w: Math.min(q.w - 12, 860),
      h,
    };
  };
  const look = now => {
    const q = Q[i],
      c = q.st.reduce((a, s) => [a[0] + s.x / q.st.length, a[1] + s.y / q.st.length], [0, 0]);
    S.fly(
      S.fit(
        [...q.st.map(s => [s.x, s.y]), [c[0] - 1500, c[1] - 1100], [c[0] + 1500, c[1] + 1100]],
        area().map,
        0.3,
        20,
      ),
      now === true ? 0 : 1500,
    );
  };
  return {
    a: 0,
    enter() {
      if (!first) i = (i + 1) % Q.length;
      first = false;
      t0 = performance.now() + 1000;
      look();
    },
    look,
    click() {
      i = (i + 1) % Q.length;
      t0 = performance.now() + 1000;
      look();
    },
    cursor: 'pointer',
    draw(g, now) {
      const live = S.now === this,
        q = Q[i],
        t = calm ? 1e9 : now - t0,
        b = area(),
        N = q.n.length,
        m = top[i],
        w = b.w / N;
      if (live && !calm && t > HOLD) this.click();
      const f = calm ? N : clamp((t - 200) / 4200, 0, 1) * N,
        k = Math.min(N - 1, Math.floor(f)),
        peak = q.n.indexOf(m),
        now_ = calm ? peak : k,
        part = clamp(f - k, 0, 1),
        v = f <= 0 ? 0 : mix(k ? q.n[k - 1] : 0, q.n[now_], calm ? 1 : part),
        r = Math.sqrt(v / m) * (S.narrow ? 34 : 62 * S.f);
      T.forEach(s => {
        if (s.n > 0) S.dot(g, S.X(s.x), S.Y(s.y), 2.4, '#5f6269');
      });
      for (const s of q.st) {
        const x = S.X(s.x),
          y = S.Y(s.y),
          R = (r / Math.sqrt(q.st.length)) * 1.2;
        S.dot(g, x, y, R, 'rgba(255,255,255,.22)');
        if (R > 1) S.ring(g, x, y, R, '#fff', 2);
        S.dot(g, x, y, 4, '#fff');
      }
      const s = q.st[0];
      S.tag(g, q.place, S.X(s.x), S.Y(s.y), (r / Math.sqrt(q.st.length)) * 1.2 + 4, {
        bold: true,
        size: S.narrow ? 14 : 16 * S.f,
        avoid: [],
      });
      const a = clamp((t + 500) / 500, 0, 1);
      S.caption(g, el, q.date, '', a);
      if (!S.narrow) S.caption(g, el, '', q.title, a, S.room(el).y + 48 * S.f);
      else S.caption(g, el, '', q.title, a, S.room(el).y + 32);
      g.font = `400 ${S.narrow ? 13 : 14.5 * S.f}px "Schibsted Grotesk", sans-serif`;
      g.textBaseline = 'middle';
      q.n.forEach((n, j) => {
        // rides hour by hour, the small mark is a normal day
        const u = clamp(f - j, 0, 1),
          H = (n / m) * (b.h - 34) * out(u),
          X = b.x + j * w;
        if (H > 0.5) {
          g.beginPath();
          g.roundRect(X + w * 0.14, b.y + b.h - 26 - H, w * 0.72, H, [3, 3, 0, 0]);
          g.fillStyle = j === peak ? '#fff' : '#6d7078';
          g.fill();
        }
        const Y = b.y + b.h - 26 - (q.u[j] / m) * (b.h - 34);
        g.fillStyle = '#ffb224';
        g.fillRect(X + w * 0.06, Y - 1, w * 0.88, 2);
        if (j % (N > 13 && S.narrow ? 4 : N > 11 || S.narrow ? 2 : 1) === 0) {
          g.textAlign = 'center';
          g.fillStyle = '#93959b';
          g.fillText(`${(q.h0 + j) % 24}:00`, X + w / 2, b.y + b.h - 10);
        }
        if (j === peak && u >= 1) {
          g.textAlign = 'center';
          g.fillStyle = '#fff';
          g.font = `600 ${S.narrow ? 14 : 16 * S.f}px "Schibsted Grotesk", sans-serif`;
          g.fillText(num(n), X + w / 2, b.y + b.h - 26 - H - 12);
          g.font = `400 ${S.narrow ? 13 : 14.5 * S.f}px "Schibsted Grotesk", sans-serif`;
        }
      });
      return live && !calm;
    },
  };
}
