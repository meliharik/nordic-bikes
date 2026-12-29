import { $, Line, YOU, MACHINE, REAL, GREY, calm, clamp, mix, ease, num, tip } from '../lib.js';
import { Chart, nice } from '../chart.js';
import { chart, columns } from './common.js';

const pct = v => `${v < 0 ? '−' : ''}${num(Math.abs(v))}%`;

/** Rides for each stand in the one month that all cities share. */
export const busy = columns('busy', D => ({
  v: D.busy,
  mark: [0],
  text: 'Rides a day for each stand, July 2019',
  names: () => D.names,
  read: i =>
    `<b>${D.names[i]}</b><br>${num(D.busy[i])} rides a day at each stand<br>${num(D.busyraw[i])} rides a day in the city`,
}));

/** Riders lost at freezing point. */
export const frost = columns('frost', D => ({
  v: D.frost.map(q => q[1]),
  mark: [0],
  step: 10,
  say: pct,
  text: 'Rides at freezing point, compared with 15 degrees',
  names: () => D.frost.map(q => q[0]),
  read: i => `<b>${D.frost[i][0]}</b><br>${num(-D.frost[i][1])}% fewer rides at freezing point`,
}));

/** Bikes lost with every ten metres of height. */
export const slope = columns('slope', D => ({
  v: D.slope.map(q => Math.max(0, q[1])),
  mark: [0],
  text: 'Bikes lost for every ten metres of height, of 100',
  names: () => D.slope.map(q => q[0]),
  read: i =>
    `<b>${D.slope[i][0]}</b><br>${D.slope[i][1] < 0.05 ? 'no difference' : `${num(D.slope[i][1], 1)} bikes for every ten metres`}`,
}));

/** What share of a workday's rides starts in each hour. */
export function rhythm(S, D) {
  const el = $('#rhythm'),
    xs = [...Array(20)].map((_, i) => i + 5),
    P = D.rhythm.map(r => xs.map(h => [h, r[h % 24]])),
    n = D.names,
    [y, yt] = nice(Math.max(...P.flat().map(p => p[1])));
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [5, 24],
      y: [0, y],
      xs,
      yt: yt.map(([v, t]) => [v, t + '%']),
      xt: c =>
        (c ? [6, 12, 18, 24] : [6, 9, 12, 15, 18, 21, 24]).map(h => [h, h < 24 ? `${h}:00` : c ? '24:00' : 'midnight']),
      lines: [
        ...n.map((name, i) => ({ name, color: '#6d7078', w: 2.4, parts: [P[i]] })).slice(1),
        { name: n[0], color: REAL, w: 4.5, parts: [P[0]], at: P[0][16], off: [-6, -24] },
      ],
      notes: [],
      marks: [],
    }),
    {
      text: 'Workday rides by hour, July 2019. White is Tartu',
      read: i =>
        `<b>${xs[i] % 24}:00 to ${(xs[i] + 1) % 24}:00</b><br>${n.map((q, k) => `${q} ${num(P[k][i][1], 1)}%`).join('<br>')}`,
    },
  );
}

/** A hundred rides of every city as dots. White is late. */
export function hurry(S, D) {
  const el = $('#hurry'),
    n = D.names;
  let t0 = 0,
    seen = false;
  const grid = () => {
    const q = S.room(el),
      c = S.narrow ? 3 : n.length > 3 ? 3 : n.length,
      r = Math.ceil(n.length / c),
      top = S.narrow ? 26 : 46,
      w = q.w / c,
      h = (q.h - top) / r,
      s = Math.min((w - (S.narrow ? 14 : 44)) / 10, (h - (S.narrow ? 32 : 74)) / 10, 24 * S.f);
    return {
      s,
      at: i => [
        q.x + (i % c) * Math.min(w, s * 10 + 64 * S.f),
        q.y + top + Math.floor(i / c) * Math.min(h, s * 10 + 86 * S.f),
      ],
    };
  };
  return {
    a: 0,
    dim: 0.13,
    enter() {
      if (!seen) {
        seen = true;
        t0 = performance.now() + 400;
      }
      S.wake();
    },
    draw(g, now) {
      const t = calm ? 1e9 : now - t0,
        { s, at } = grid();
      let busy = false;
      n.forEach((name, i) => {
        const [x, y] = at(i),
          late = D.hurry[i],
          u = clamp((t - i * 160) / 900, 0, 1),
          v = clamp((t - 1100 - i * 220) / 1100, 0, 1);
        if (v < 1) busy = true;
        if (u <= 0) return;
        for (let k = 0; k < 100; k++) {
          const a = clamp(u * 1.6 - (k / 100) * 0.6, 0, 1),
            on = k < late && v * late > k;
          if (a <= 0) continue;
          S.dot(
            g,
            x + ((k % 10) + 0.5) * s,
            y + (Math.floor(k / 10) + 0.5) * s,
            s * (on ? 0.36 : 0.25) * a,
            on ? '#fff' : '#4d5057',
          );
        }
        g.save();
        g.globalAlpha *= u;
        g.textAlign = 'left';
        g.textBaseline = 'alphabetic';
        g.fillStyle = '#fff';
        g.font = `500 ${S.narrow ? 20 : 30 * S.f}px Finlandica, sans-serif`;
        const Y = y + s * 10 + (S.narrow ? 21 : 36 * S.f),
          m = String(Math.round(late * v));
        g.fillText(m, x + s * 0.16, Y);
        const w = g.measureText(m).width;
        g.font = `400 ${S.narrow ? 13 : 17 * S.f}px "Schibsted Grotesk", sans-serif`;
        g.fillStyle = '#c9c9c6';
        g.fillText(name, x + s * 0.16 + w + 8, Y);
        g.restore();
      });
      S.caption(g, el, 'Of 100 rides, white took their time');
      return busy;
    },
  };
}

/** What a forecast explains, and the most that is possible. */
export function known(S, D) {
  const el = $('#known'),
    Q = D.known,
    c = new Chart(S, el, {
      x: [-0.6, Q.length - 0.4],
      y: [0, 100],
      xs: Q.map((_, i) => i),
      yt: [
        [0, '0%'],
        [25, '25%'],
        [50, '50%'],
        [75, '75%'],
        [100, '100%'],
      ],
      xt: Q.map((q, i) => [i, q[0]]),
      cols: Q.map((q, i) => [i, q[1], MACHINE]),
      notes: [],
      ceil: Q.map((q, i) => [i, q[2]]),
    });
  return chart(S, el, c, {
    text: 'Ups and downs explained, one day ahead',
    read: i => `<b>${Q[i][0]}</b><br>my forecast ${num(Q[i][1])}%<br>the most that is possible ${num(Q[i][2])}%`,
  });
}

/** The two graphs of the thesis on the map of Tartu, one after the other. */
export function graphs(S, D) {
  const el = $('#graphs'),
    T = S.stands,
    G = D.graph,
    HOLD = 6400,
    FADE = 900,
    E = [];
  let t0 = 0;
  G.out.forEach((q, i) =>
    q.slice(0, 4).forEach((j, k) => {
      if (j < i && G.out[j].slice(0, 4).includes(i)) return;
      E.push([T[i], T[j], k]);
    }),
  );
  const R = G.ways.map(([n, p]) => {
      const line = Line.read(p);
      return { n, line, mid: line.at(line.L / 2) };
    }),
    top = Math.max(...R.map(r => r.n)),
    N = [];
  G.near.forEach((q, i) =>
    q.forEach(j => {
      if (i < j && Math.hypot(R[i].mid[0] - R[j].mid[0], R[i].mid[1] - R[j].mid[1]) > 60) N.push([i, j]);
    }),
  );
  const pts = T.filter(s => Math.hypot(s.x, s.y) < 3100).map(s => [s.x, s.y]),
    frame = () => S.fit(pts, S.room(el), 0.3, S.narrow ? 12 : 26);
  const curve = (g, a, b, k) => {
    const x = S.X(a[0]),
      y = S.Y(a[1]),
      X = S.X(b[0]),
      Y = S.Y(b[1]);
    g.moveTo(x, y);
    g.quadraticCurveTo((x + X) / 2 + (Y - y) * k, (y + Y) / 2 - (X - x) * k, X, Y);
  };
  return {
    a: 0,
    dim: 0.55,
    enter() {
      S.fly(frame());
      t0 = performance.now() + 900;
    },
    look: now => S.fly(frame(), now === true ? 0 : 900),
    draw(g, now) {
      const live = S.now === this,
        t = calm ? 0 : Math.max(0, now - t0),
        k = Math.floor(t / HOLD) % 2,
        s = t % HOLD,
        f = calm ? 1 : Math.min(clamp(s / FADE, 0, 1), clamp((HOLD - s) / 420, 0, 1)),
        u = calm ? 1 : ease(clamp(s / 1700, 0, 1));
      g.save();
      g.globalAlpha *= f;
      if (k === 0) {
        E.forEach(([a, b, i], j) => {
          const v = clamp(u * 1.7 - (j / E.length) * 0.7, 0, 1);
          if (v <= 0) return;
          g.beginPath();
          curve(g, [a.x, a.y], [b.x, b.y], 0.12);
          g.strokeStyle = `rgba(255,255,255,${(0.5 - i * 0.09) * v})`;
          g.lineWidth = S.narrow ? 1 : 1.5;
          g.stroke();
        });
        T.forEach(s => S.dot(g, S.X(s.x), S.Y(s.y), S.narrow ? 3 : 5, '#fff'));
      } else {
        R.forEach((r, j) => {
          const v = clamp(u * 1.6 - (j / R.length) * 0.6, 0, 1);
          if (v <= 0) return;
          g.beginPath();
          r.line.trace(g, S, 0, r.line.L * v);
          g.strokeStyle = `rgba(167,139,255,${0.1 + (0.42 * r.n) / top})`;
          g.lineWidth = S.narrow ? 1.6 : 2.6;
          g.stroke();
        });
        g.beginPath();
        for (const [i, j] of N) curve(g, R[i].mid, R[j].mid, 0.1);
        g.strokeStyle = `rgba(255,255,255,${0.1 * u})`;
        g.lineWidth = 0.8;
        g.stroke();
        R.forEach(r =>
          S.dot(g, S.X(r.mid[0]), S.Y(r.mid[1]), (S.narrow ? 1.6 : 2.2) + ((S.narrow ? 2 : 3.4) * r.n) / top, MACHINE),
        );
      }
      S.caption(g, el, k ? 'Graph two:' : 'Graph one:', k ? 'routes that share streets' : 'stands that trade bikes');
      g.restore();
      return live && !calm;
    },
  };
}

/** How much a forecast improves when it also sees the routes. */
export const gain = columns('gain', D => ({
  v: D.known
    .map(q => [q[0], D.gain[q[0]]])
    .sort((a, b) => b[1] - a[1])
    .map(q => q[1]),
  mark: [0],
  say: v => num(v, 1) + '%',
  text: 'Error removed by the graph of routes',
  names: () =>
    D.known
      .map(q => [q[0], D.gain[q[0]]])
      .sort((a, b) => b[1] - a[1])
      .map(q => q[0]),
  read: i => {
    const q = D.known.map(q => [q[0], D.gain[q[0]]]).sort((a, b) => b[1] - a[1])[i];
    return `<b>${q[0]}</b><br>${num(q[1], 1)}% less error`;
  },
}));

/** Forecasting Tartu with a network from elsewhere, by days of local rides. */
export function borrow(S, D) {
  const el = $('#borrow'),
    Q = D.borrow,
    X = Q.map((_, i) => i),
    of = k => Q.map((q, i) => [i, q[k]]);
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [-0.15, Q.length - 0.85],
      y: [40, 80],
      xs: X,
      yt: [
        [40, '40%'],
        [50, '50%'],
        [60, '60%'],
        [70, '70%'],
        [80, '80%'],
      ],
      xt: n => Q.map((q, i) => [i, n ? `${q[0]} d` : `${q[0]} days`]),
      lines: [
        { name: 'The usual day', color: GREY, w: 3, parts: [of(3)], dots: true, at: of(3)[0], off: [14, 20] },
        { name: 'Trained in Tartu', color: REAL, w: 3, parts: [of(2)], dots: true, at: of(2)[2], off: [-30, 26] },
        {
          name: 'Trained elsewhere',
          color: MACHINE,
          w: 4.5,
          parts: [of(1)],
          dots: true,
          at: of(1)[1],
          off: [-50, -24],
        },
      ],
      line: [77, 'The best possible'],
    }),
    {
      text: 'Explained in Tartu, by days of local rides to look at',
      read: i =>
        `<b>After ${Q[i][0]} days</b><br>trained elsewhere ${num(Q[i][1])}%<br>trained in Tartu ${num(Q[i][2])}%<br>the usual day ${num(Q[i][3])}%`,
    },
  );
}

/** Norway: every year compared with 2019. */
export function fall(S, D) {
  const el = $('#fall'),
    Q = D.fall,
    xs = Q[0][1].map(q => q[0]),
    C = [REAL, '#a9acb3', '#6d7078'],
    [o, b, t] = Q.map(q => q[1].map(p => [p[0], p[1]]));
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [2018.8, 2026.4],
      y: [0, 125],
      xs,
      yt: [
        [0, '0'],
        [25, '25'],
        [50, '50'],
        [75, '75'],
        [100, '100'],
      ],
      xt: n => xs.filter((_, i) => !n || i % 2 === 0).map(y => [y, String(y)]),
      lines: [
        { name: 'Bergen', color: C[2], w: 3.5, parts: [b], dots: true, at: b[1], off: [12, -16] },
        { name: 'Trondheim', color: C[1], w: 3.5, parts: [t], dots: true, at: t[2], off: [-34, 28] },
        { name: 'Oslo', color: C[0], w: 4, parts: [o], dots: true, at: o[1], off: [18, -17] },
      ],
    }),
    {
      text: 'Rides in each year, when 2019 is 100',
      read: i => `<b>${xs[i]}</b><br>${Q.map(q => `${q[0]} ${num(q[1][i][2])} rides`).join('<br>')}`,
    },
  );
}
