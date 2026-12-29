import { $, Line, YOU, MACHINE, REAL, GREY, WEEK, calm, clamp, mix, ease, num, tip } from '../lib.js';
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

/** Norway: which rides disappeared, by distance, in all three cities. */
export function hops(S, D) {
  const el = $('#hops'),
    Q = D.hops,
    N = Q[0][1].length,
    C = [REAL, '#a9acb3', '#6d7078'],
    of = i => Q[i][1].map((b, k) => [k, b[2]]),
    km = v => num(v, v % 1 ? ((v * 10) % 1 ? 2 : 1) : 0),
    name = (k, n) => {
      const [a, b] = Q[0][1][k];
      if (!k) return n ? '<0.8' : 'under\n0.75 km';
      if (k === N - 1) return n ? '>5' : 'over\n5 km';
      return n ? num((a + b) / 2, 1) : `${km(a)} to\n${km(b)} km`;
    };
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [-0.25, N - 0.75],
      y: [-80, 0],
      xs: [...Array(N)].map((_, k) => k),
      yt: [0, -20, -40, -60, -80].map(v => [v, v ? pct(v) : 'same']),
      xt: n => [...Array(N)].map((_, k) => [k, name(k, n)]),
      top: true,
      lines: [
        { name: 'Trondheim', color: C[1], w: 3.5, parts: [of(2)], dots: true, at: of(2)[2], off: [-30, 30] },
        { name: 'Bergen', color: C[2], w: 3.5, parts: [of(1)], dots: true, at: of(1)[5], off: [-24, -24] },
        { name: 'Oslo', color: C[0], w: 4, parts: [of(0)], dots: true, at: of(0)[3], off: [-40, -26] },
      ],
    }),
    {
      text: 'Rides lost from 2019 to 2023, by length of the way',
      read: k => `<b>${name(k).replace('\n', ' ')}</b><br>${Q.map(q => `${q[0]} ${pct(q[1][k][2])}`).join('<br>')}`,
    },
  );
}

/** Norway: how much of the workday is commuting. */
export function commute(S, D) {
  const el = $('#commute'),
    Q = D.rush,
    xs = Q[0][1].map(q => q[0]),
    C = [REAL, '#a9acb3', '#6d7078'];
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [xs[0] - 0.2, xs.at(-1) + 0.4],
      y: [38, 56],
      xs,
      yt: [40, 45, 50, 55].map(v => [v, `${v}%`]),
      xt: n => xs.filter((_, i) => !n || i % 2 === 0).map(y => [y, String(y)]),
      lines: [
        { name: 'Trondheim', color: C[1], w: 3.5, parts: [Q[2][1]], dots: true, at: Q[2][1][5], off: [-64, 28] },
        { name: 'Bergen', color: C[2], w: 3.5, parts: [Q[1][1]], dots: true, at: Q[1][1][5], off: [-40, -26] },
        { name: 'Oslo', color: C[0], w: 4, parts: [Q[0][1]], dots: true, at: Q[0][1][0], off: [2, -26] },
      ],
    }),
    {
      text: 'Workday rides that start in rush hour, 6 to 9 and 15 to 18',
      read: i => `<b>${xs[i]}</b><br>${Q.map(q => `${q[0]} ${num(q[1][i][1], 1)}%`).join('<br>')}`,
    },
  );
}

/** An average week of every city, each with its own scale. */
export function weeks(S, D) {
  const el = $('#weeks'),
    Q = D.weeks.map(([name, w], i) => ({ name, w, top: Math.max(...w), rush: D.weekrush[i] })),
    DAWN = 5;
  let t0 = 0,
    seen = false,
    hot = null;
  const at = (q, d, c) => {
    const h = (DAWN + c) % 24,
      day = (d + (h < DAWN ? 1 : 0)) % 7;
    return { day, h, v: q.w[day * 24 + h] };
  };
  const box = i => {
    const q = S.room(el),
      n = S.narrow,
      gx = n ? 16 : 54 * S.f,
      head = n ? 21 : 46 * S.f,
      top = n ? 20 : 40,
      w = Math.min((q.w - gx) / 48, n ? 9 : 19 * S.f),
      h = Math.min((q.h - top) / 3 / 7 - (head + (n ? 6 : 16)) / 7, w * 1.5);
    return {
      x: q.x + (i % 2) * (w * 24 + gx),
      y: q.y + top + Math.floor(i / 2) * (h * 7 + head + (n ? 6 : 20)) + head,
      w,
      h,
      n,
    };
  };
  const find = (x, y) => {
    for (const [i, q] of Q.entries()) {
      const b = box(i),
        c = Math.floor((x - b.x) / b.w),
        d = Math.floor((y - b.y) / b.h);
      if (c >= 0 && c < 24 && d >= 0 && d < 7) return { i, c, d, ...at(q, d, c) };
    }
    return null;
  };
  return {
    a: 0,
    dim: 0,
    enter() {
      if (!seen) t0 = performance.now() + 250;
      seen = true;
      S.wake();
    },
    move(x, y) {
      hot = find(x, y);
      tip(
        hot
          ? `<b>${Q[hot.i].name}</b><br>${WEEK[hot.day]}, ${hot.h}:00 to ${(hot.h + 1) % 24}:00<br>${num(hot.v / 10, 2)}% of the week`
          : '',
        x,
        y,
      );
      S.wake();
    },
    away() {
      hot = null;
      tip();
      S.wake();
    },
    leave() {
      this.away();
    },
    click(x, y) {
      this.move(x, y);
    },
    draw(g, now) {
      const t = calm ? 1e9 : now - t0;
      let busy = false;
      Q.forEach((q, i) => {
        const b = box(i),
          u = clamp((t - i * 170) / 1100, 0, 1),
          gap = b.n ? 0.6 : 1.6;
        if (u < 1) busy = true;
        if (u <= 0) return;
        g.save();
        g.globalAlpha *= clamp(u * 2, 0, 1);
        g.textBaseline = 'alphabetic';
        g.textAlign = 'left';
        g.fillStyle = '#fff';
        g.font = `600 ${b.n ? 14 : 18 * S.f}px "Schibsted Grotesk", sans-serif`;
        g.fillText(q.name, b.x, b.y - (b.n ? 8 : 14));
        g.textAlign = 'right';
        g.fillStyle = '#c9c9c6';
        g.font = `400 ${b.n ? 12.5 : 15 * S.f}px "Schibsted Grotesk", sans-serif`;
        g.fillText(b.n ? `${q.rush}%` : `${q.rush}% in rush hour`, b.x + b.w * 24, b.y - (b.n ? 8 : 14));
        g.fillStyle = '#fff';
        for (const h of [6, 15])
          g.fillRect(b.x + (h - DAWN) * b.w, b.y - (b.n ? 3.5 : 6), b.w * 3 - 1.5, b.n ? 1.2 : 2);
        g.restore();
        for (let d = 0; d < 7; d++)
          for (let c = 0; c < 24; c++) {
            const a = clamp(u * 2.2 - (c / 24) * 1.2, 0, 1),
              k = Math.pow(at(q, d, c).v / q.top, 0.85);
            if (a <= 0) continue;
            g.globalAlpha = a * this.a;
            g.fillStyle =
              hot?.i === i && hot.c === c && hot.d === d
                ? YOU
                : `rgb(${[18, 19, 22].map(v => Math.round(mix(v, 255, k))).join(',')})`;
            g.beginPath();
            g.roundRect(b.x + c * b.w + gap / 2, b.y + d * b.h + gap / 2, b.w - gap, b.h - gap, b.n ? 0.8 : 2);
            g.fill();
          }
        g.globalAlpha = this.a;
      });
      S.caption(
        g,
        el,
        S.narrow ? 'Monday to Sunday, 5:00 to 5:00' : 'Monday to Sunday, from five in the morning until five',
      );
      return busy;
    },
  };
}

/** The same steepness in five cities, and one of them had two kinds of bikes. */
export function climb(S, D) {
  const el = $('#climb'),
    Q = D.climb.map(([name, p]) => ({ name, p, line: p.map(q => [q[0], q[1]]) })),
    by = name => Q.find(q => q.name === name),
    others = Q.filter(q => !q.name.startsWith('Tartu')),
    a = by('Tartu, regular'),
    b = by('Tartu, electric'),
    xs = a.line.map(q => q[0]),
    sign = v => `${v < 0 ? '−' : '+'}${num(Math.abs(v))}%`;
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [0, 2.75],
      y: [-20, 47],
      xs,
      yt: [-20, -10, 0, 10, 20, 30, 40].map(v => [v, v ? sign(v) : 'same']),
      xt: [
        [0.02, 'flat'],
        [1, '1 m'],
        [2, '2 m'],
      ],
      lines: [
        ...others.map(q => ({ name: q.name, color: '#5c5f67', w: 2.6, parts: [q.line] })),
        {
          name: 'Tartu, electric bike',
          color: YOU,
          w: 4.5,
          parts: [b.line],
          band: b.p.map(q => [q[0], q[2], q[3]]),
          shade: 'rgba(255,178,36,.14)',
          dots: true,
          at: b.line[1],
          off: [-10, 40],
        },
        {
          name: 'Tartu, regular bike',
          color: REAL,
          w: 4,
          parts: [a.line],
          dots: true,
          at: a.line[2],
          off: [-190, -26],
          offn: [-150, -30],
        },
      ],
    }),
    {
      text: S.narrow
        ? 'Extra time uphill, by metres climbed in a hundred'
        : 'Extra time uphill, by metres climbed in a hundred. Grey are Oslo, Bergen, Trondheim and Helsinki',
      read: i =>
        `<b>${num(xs[i], 2)} m in a hundred</b><br>${[a, b, ...others]
          .map(q => [q.name, q.line.find(p => p[0] === xs[i])])
          .filter(q => q[1])
          .map(([name, p]) => `${name} ${sign(p[1])}`)
          .join('<br>')}`,
    },
  );
}
