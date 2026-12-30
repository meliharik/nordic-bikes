import { $, Line, YOU, MACHINE, REAL, GREY, calm, clamp, mix, ease, num, tip } from '../lib.js';
import { Chart, nice } from '../chart.js';
import { chart, columns } from './common.js';
import { ranges } from './study.js';

const FONT = '"Schibsted Grotesk", sans-serif',
  LESS = '#5aa9ff',
  signed = (v, d = 0) => `${v < 0 ? '−' : '+'}${num(Math.abs(v), d)}`,
  points = v => (Math.abs(v) < 0.05 ? '0' : signed(v, 1)),
  percents = (a, b, s) => [...Array(Math.round((b - a) / s) + 1)].map((_, i) => [a + i * s, `${a + i * s}%`]);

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

/** Stands sorted by their hours alone. One kind after the other lights up, on the map and in the list. */
const KIND = { work: YOU, home: LESS, centre: REAL, free: '#59dfa6', night: '#e23c86' };
export function kinds(S, D) {
  const el = $('#kinds'),
    T = S.stands,
    Q = D.kinds.map(q => ({ ...q, color: KIND[q.role] })),
    of = new Map(Q.flatMap((q, i) => q.stands.map(k => [k, i]))),
    HOLD = 2600,
    most = Math.max(...Q.flatMap(q => q.stands.map(k => T[k].n))),
    big = clamp(24 * Math.sqrt(70 / of.size), 11, 24) * (of.size > 200 ? 1.15 : 1);
  let t0 = 0,
    hot = -1,
    at = -1;
  $('#kindlist').innerHTML = Q.map(q => {
    const v = [...q.hours.slice(5), ...q.hours.slice(0, 5)],
      top = Math.max(...v);
    return `<div style="--c:${q.color}"><dt>${q.name}<small>${q.stands.length} stands</small></dt><dd><svg viewBox="0 0 120 30" preserveAspectRatio="none" aria-hidden="true">${v
      .map((n, i) => {
        const h = Math.max(0.6, (n / top) * 30);
        return `<rect x="${i * 5 + 0.6}" y="${30 - h}" width="3.8" height="${h}"/>`;
      })
      .join('')}</svg></dd></div>`;
  }).join('');
  const rows = [...$('#kindlist').children],
    R = s => Math.max(2.4, Math.sqrt(s.n / most) * big) * (S.narrow ? 0.62 : S.f),
    frame = () => S.fit(S.inner, S.room(el), 0.3, S.narrow ? 14 : 30),
    light = i => {
      if (i === at) return;
      at = i;
      rows.forEach((r, k) => r.classList.toggle('off', i >= 0 && k !== i));
    },
    hold = i => {
      hot = i;
      S.wake();
    };
  rows.forEach((r, i) => {
    r.onpointerenter = () => hold(i);
    r.onpointerleave = () => hold(-1);
  });
  return {
    a: 0,
    dim: 0.6,
    enter() {
      t0 = performance.now() + 2600;
      S.fly(frame());
    },
    view: frame,
    look: now => S.fly(frame(), now === true ? 0 : 900),
    move(x, y) {
      let best = -1,
        d = 24;
      for (const k of of.keys()) {
        const e = Math.max(0, Math.hypot(S.X(T[k].x) - x, S.Y(T[k].y) - y) - R(T[k]) * 0.7);
        if (e < d) {
          d = e;
          best = k;
        }
      }
      hold(best < 0 ? -1 : of.get(best));
      tip(best < 0 ? '' : `<b>${T[best].name}</b><br>${Q[of.get(best)].name}`, x, y);
    },
    away() {
      hold(-1);
      tip();
    },
    leave() {
      this.away();
    },
    click(x, y) {
      this.move(x, y);
    },
    draw(g, now) {
      const t = now - t0;
      // first all together, then one kind at a time, then all again
      const k = t < 0 || calm ? 0 : Math.floor(t / HOLD) % (Q.length + 1);
      light(hot >= 0 ? hot : t < 0 || calm || k === Q.length ? -1 : k);
      const some = [...of].sort((a, b) => (a[1] === at) - (b[1] === at));
      for (const [k, i] of some) {
        const s = T[k],
          on = at < 0 || i === at,
          x = S.X(s.x),
          y = S.Y(s.y),
          r = R(s);
        g.save();
        g.globalAlpha *= on ? 1 : 0.16;
        S.dot(g, x, y, r + 1.4, '#000');
        g.save();
        g.globalAlpha *= 0.62;
        S.dot(g, x, y, r, Q[i].color);
        g.restore();
        S.ring(g, x, y, r, Q[i].color, 1.5);
        g.restore();
      }
      S.caption(g, el, at < 0 ? 'All kinds' : S.narrow ? '' : 'This kind:', at < 0 ? '' : Q[at].name);
      S.scale(g, el);
      return S.now === this && !calm;
    },
  };
}

/** How far every new piece of knowledge lifts a forecast above the habit of a stand, on its way to the best possible. */
export function looks(S, D) {
  const el = $('#looks'),
    { habit, best, steps } = D.looks,
    to = steps.map(q => q[2]),
    from = [habit, ...to.slice(0, -1)],
    low = Math.floor((Math.min(habit, ...to) - 1.5) / 2) * 2,
    c = new Chart(S, el, {
      x: [-0.62, steps.length - 0.38],
      y: [low, best + 1.4],
      xs: steps.map((_, i) => i),
      yt: percents(Math.ceil(low / 5) * 5, Math.floor(best / 5) * 5, 5),
      xt: n => steps.map((q, i) => [i, q[n ? 1 : 0]]),
      cols: steps.map((_, i) => [i, to[i], to[i] < from[i] ? LESS : MACHINE, from[i]]),
      lines: [
        {
          name: 'The most that is possible',
          color: '#8a8d93',
          w: 1.6,
          dash: [5, 6],
          parts: [
            [
              [-0.62, best],
              [steps.length - 0.38, best],
            ],
          ],
        },
        {
          name: 'The habit alone',
          color: '#fff',
          w: 2,
          parts: [
            [
              [-0.62, habit],
              [steps.length - 0.38, habit],
            ],
          ],
        },
        ...steps.slice(1).map((_, i) => ({
          name: '',
          color: '#5c5f67',
          w: 1.2,
          parts: [
            [
              [i, to[i]],
              [i + 1, to[i]],
            ],
          ],
        })),
      ],
      notes: steps.map((_, i) => [i, to[i], points(to[i] - from[i]), to[i] - from[i] < -0.05]),
    }),
    o = chart(S, el, c, {
      text: S.narrow
        ? 'Explained, one day ahead'
        : 'Ups and downs explained one day ahead, with one piece of knowledge after the other',
      read: i => `<b>${steps[i][0].replace('\n', ' ')}</b><br>${signed(to[i] - from[i], 1)} points, now ${num(to[i])}%`,
    }),
    draw = o.draw;
  c.o.xs = steps.map((_, i) => i);
  o.draw = function (g, now) {
    const busy = draw.call(this, g, now),
      b = c.b,
      size = b.n ? 12.5 : 15 * S.f;
    g.font = `400 ${size}px ${FONT}`;
    g.textBaseline = 'middle';
    g.textAlign = 'right';
    g.lineJoin = 'round';
    for (const [v, text, up] of [
      [best, 'The most that is possible', -1],
      [habit, 'The habit alone', to.at(-1) < habit ? -1 : 1],
    ]) {
      const y = c.Y(v) + up * (size * 0.5 + 6);
      g.lineWidth = 5;
      g.strokeStyle = '#000';
      g.strokeText(text, b.x + b.w, y);
      g.fillStyle = '#c9c9c6';
      g.fillText(text, b.x + b.w, y);
    }
    return busy;
  };
  return o;
}

/** The two graphs of the thesis on the map of a city, one after the other. */
export function graphs(S, D) {
  const el = $('#graphs'),
    G = D.graph,
    T = G.at ? G.at.map(k => S.stands[k]) : S.stands, // the stands that the forecast knows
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
  const pts = G.at ? S.inner : T.filter(s => Math.hypot(s.x, s.y) < 3100).map(s => [s.x, s.y]),
    big = clamp(Math.sqrt(90 / T.length), 0.5, 1),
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
          g.strokeStyle = `rgba(255,255,255,${(0.5 - i * 0.09) * v * mix(0.7, 1, big)})`;
          g.lineWidth = (S.narrow ? 1 : 1.5) * mix(0.6, 1, big);
          g.stroke();
        });
        T.forEach(s => S.dot(g, S.X(s.x), S.Y(s.y), (S.narrow ? 3 : 5) * big, '#fff'));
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

/** A real stand in a real week: columns are bikes that left, the line is what the machine said a day before. */
export function one(S, D) {
  const el = $('#one'),
    W = D.one,
    N = W.hours.length,
    G = N + 1.5,
    xs = [],
    at = [];
  W.days.forEach((d, i) =>
    W.hours.forEach((h, j) => {
      xs.push(i * G + j);
      at.push([d, h, d.real[j], d.model[j]]);
    }),
  );
  const [top, yt] = nice(Math.max(...at.map(q => Math.max(q[2], q[3]))));
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [-0.8, W.days.length * G - 1.7],
      y: [0, top],
      xs,
      yt,
      xt: n => W.days.map((d, i) => [i * G + (N - 1) / 2, n ? d.day.slice(0, 3) : `${d.day.slice(0, 3)} ${d.date}`]),
      cols: at.map((q, i) => [xs[i], q[2], '#8a8d93']),
      lines: [
        {
          name: 'Forecast',
          color: MACHINE,
          w: 3.2,
          parts: W.days.map((d, i) => d.model.map((v, j) => [i * G + j, v])),
        },
      ],
    }),
    {
      text: S.narrow
        ? `Bikes leaving ${W.stand} each hour`
        : `Bikes leaving ${W.stand} in each hour. The line is the forecast of the day before`,
      read: i => {
        const [d, h, a, b] = at[i];
        return `<b>${d.day} ${d.date} ${d.month}, ${h}:00</b><br>${num(a)} ${a === 1 ? 'bike' : 'bikes'} left<br>forecast ${num(b, 1)}`;
      },
    },
  );
}

/** How many more rides go to a place when a cycle lane leads all the way to it. */
export const lanes = columns('lanes', (D, S) => ({
  v: D.lanes.map(q => q[1]),
  range: D.lanes.map(q => [q[2], q[3]]),
  mark: D.lanes.map((_, i) => i),
  color: () => '#8a8d93',
  say: v => `+${num(v)}%`,
  yt: percents(0, 120, 20),
  text: S.narrow
    ? 'More rides when a lane leads all the way'
    : 'More rides when a cycle lane leads all the way, same distance and same size',
  names: () => D.lanes.map(q => q[0]),
  read: i =>
    `<b>${D.lanes[i][0]}</b><br>+${num(D.lanes[i][1])}% rides<br>likely +${num(D.lanes[i][2])} to +${num(D.lanes[i][3])}%`,
}));

/** From the past, the hour and the streets to one number. Four steps, one after the other. */
export function network(S) {
  const el = $('#network'),
    HOLD = 3100,
    IN = [
      ['The last hours and days', 'past'],
      ['The calendar', 'calendar'],
      ['The weather', 'weather'],
      ['What is around', 'place'],
    ],
    SAY = [
      ['The stand looks at', 'its past, the hour, the weather'],
      ['Graph one:', 'other stands report'],
      ['Graph two:', 'routes report their streets'],
      ['And then', 'the habit is corrected'],
    ],
    // the other stands around the one in the middle, and the routes between them
    P = [
      [0.4, 0.2],
      [0.62, 0.14],
      [0.7, 0.42],
      [0.58, 0.84],
      [0.36, 0.78],
    ],
    M = [0.5, 0.48],
    bend = [0.05, -0.05, 0.055, 0.05, -0.055],
    way = (i, t) => {
      const [x, y] = P[i],
        k = Math.sin(Math.PI * t) * bend[i];
      return [mix(x, M[0], t) + (M[1] - y) * k * 1.6, mix(y, M[1], t) - (M[0] - x) * k * 2.4];
    };
  let t0 = 0;
  const box = () => {
    const q = S.room(el),
      n = S.narrow,
      w = Math.min(q.w, 1080 * S.f),
      h = Math.min(q.h - (n ? 26 : 60), n ? 330 : 640 * S.f);
    return { x: q.x + (q.w - w) / 2, y: q.y + (n ? 26 : 50) + (q.h - (n ? 26 : 60) - h) / 2, w, h, n };
  };
  return {
    a: 0,
    dim: 0,
    enter() {
      t0 = performance.now() + 500;
      S.wake();
    },
    draw(g, now) {
      const b = box(),
        X = v => b.x + v * b.w,
        Y = v => b.y + v * b.h,
        t = calm ? 3.9 * HOLD : Math.max(0, now - t0),
        k = Math.floor(t / HOLD) % 4,
        u = (t % HOLD) / HOLD,
        done = calm || t >= HOLD * 4,
        lit = i => (i === k ? 1 : done || i < k ? 0.42 : 0.16),
        size = b.n ? 12.5 : 16 * S.f,
        pulse = (at, c, r = b.n ? 2.2 : 3.6) => {
          for (const w of [0, 0.5]) {
            const v = (u * 1.7 + w) % 1;
            S.dot(g, ...at(ease(v)), r, c);
          }
        },
        words = (text, x, y, c = '#fff', align = 'left', weight = 500) => {
          g.font = `${weight} ${size}px ${FONT}`;
          g.textAlign = align;
          g.textBaseline = 'middle';
          g.fillStyle = c;
          text.split('\n').forEach((q, i, all) => g.fillText(q, x, y + (i - (all.length - 1) / 2) * size * 1.25));
        };
      S.caption(g, el, S.narrow ? '' : SAY[k][0], SAY[k][1]);
      // what the stand looks at
      g.save();
      g.globalAlpha *= Math.max(0.5, lit(0));
      const left = b.n ? 58 : 0.17 * b.w;
      IN.forEach(([long, short], i) => {
        const y = Y(0.24 + i * 0.17);
        words(b.n ? short : long, b.x, y, '#fff');
        const a = [b.x + (b.n ? left : Math.max(left, 196 * S.f)), y],
          c = [X(M[0]) - (b.n ? 9 : 17), Y(M[1])],
          q = v => {
            const s = ease(v);
            return [mix(a[0], c[0], v), mix(a[1], c[1], s)];
          };
        g.beginPath();
        for (let v = 0; v <= 1.001; v += 0.04) g[v ? 'lineTo' : 'moveTo'](...q(v));
        g.strokeStyle = `rgba(255,255,255,${k === 0 ? 0.6 : 0.3})`;
        g.lineWidth = b.n ? 1 : 1.5;
        g.stroke();
        if (k === 0 && !calm) pulse(q, '#fff');
      });
      g.restore();
      // graph two: the routes, as violet ways with a point of their own
      g.save();
      g.globalAlpha *= lit(2);
      P.forEach((_, i) => {
        g.beginPath();
        for (let v = 0; v <= 1.001; v += 0.05) {
          const [x, y] = way(i, v);
          g[v ? 'lineTo' : 'moveTo'](X(x), Y(y));
        }
        g.strokeStyle = MACHINE;
        g.lineWidth = b.n ? 2 : 3.4;
        g.stroke();
      });
      g.beginPath();
      for (const [i, j] of [
        [0, 1],
        [1, 2],
        [2, 3],
        [3, 4],
      ]) {
        const p = way(i, 0.5),
          q = way(j, 0.5);
        g.moveTo(X(p[0]), Y(p[1]));
        g.lineTo(X(q[0]), Y(q[1]));
      }
      g.setLineDash([3, 5]);
      g.strokeStyle = 'rgba(255,255,255,.7)';
      g.lineWidth = 1;
      g.stroke();
      g.setLineDash([]);
      P.forEach((_, i) => {
        const [x, y] = way(i, 0.5);
        S.dot(g, X(x), Y(y), b.n ? 5 : 9, '#000');
        S.dot(g, X(x), Y(y), b.n ? 3.6 : 6.5, MACHINE);
        if (k === 2 && !calm)
          pulse(v => {
            const q = way(i, 0.5 + v / 2);
            return [X(q[0]), Y(q[1])];
          }, '#fff');
      });
      g.restore();
      // graph one: the other stands
      g.save();
      g.globalAlpha *= lit(1);
      P.forEach(([x, y], i) => {
        g.beginPath();
        g.moveTo(X(x), Y(y));
        g.lineTo(X(M[0]), Y(M[1]));
        g.strokeStyle = 'rgba(255,255,255,.75)';
        g.lineWidth = b.n ? 1 : 1.6;
        g.stroke();
        S.dot(g, X(x), Y(y), b.n ? 6.5 : 12, '#000');
        S.dot(g, X(x), Y(y), b.n ? 4.8 : 8.5, '#fff');
        if (k === 1 && !calm) pulse(v => [X(mix(x, M[0], v)), Y(mix(y, M[1], v))], '#fff');
      });
      g.restore();
      // the stand itself
      S.dot(g, X(M[0]), Y(M[1]), b.n ? 11 : 21, '#000');
      S.dot(g, X(M[0]), Y(M[1]), b.n ? 8.5 : 16, '#fff');
      // the habit, and what becomes of it
      g.save();
      g.globalAlpha *= Math.max(0.35, lit(3));
      const e = k === 3 ? ease(clamp(u * 2.2, 0, 1)) : done || calm ? 1 : 0,
        x0 = X(b.n ? 0.84 : 0.85),
        w = b.n ? 20 : 40 * S.f,
        H = b.h * 0.42,
        low = Y(0.72);
      g.beginPath();
      g.moveTo(X(M[0]) + (b.n ? 12 : 24), Y(M[1]));
      g.lineTo(x0 - (b.n ? 8 : 18), Y(M[1]));
      g.strokeStyle = 'rgba(255,255,255,.6)';
      g.lineWidth = b.n ? 1 : 1.6;
      g.stroke();
      if (k === 3 && !calm) pulse(v => [mix(X(M[0]) + 20, x0 - 12, v), Y(M[1])], '#fff');
      g.fillStyle = '#6d7078';
      g.fillRect(x0, low - H, w, H);
      g.fillStyle = MACHINE;
      const h = mix(H, H * 0.57, e);
      g.fillRect(x0 + w * 1.35, low - h, w, h);
      g.beginPath();
      g.setLineDash([4, 5]);
      g.moveTo(x0 + w, low - H);
      g.lineTo(x0 + w * 2.35, low - H);
      g.strokeStyle = '#8a8d93';
      g.lineWidth = 1;
      g.stroke();
      g.setLineDash([]);
      words(b.n ? 'habit' : 'the habit', x0 + w / 2, low + size * 1.3, '#c9c9c6', 'center', 400);
      words(
        b.n ? 'forecast' : 'the forecast',
        x0 + w * 1.85,
        low + size * (b.n ? 2.5 : 1.3),
        '#fff',
        b.n ? 'center' : 'left',
        500,
      );
      g.restore();
      return S.now === this && !calm;
    },
  };
}

/** Which weeks the machine learned from, and which it was asked about. */
export function exam(S, D) {
  const el = $('#exam'),
    Q = D.exam,
    all = Math.max(...Q.map(q => q.learn + q.choose + q.test));
  let hot = -1,
    t0 = 0,
    seen = false;
  const box = () => {
    const q = S.room(el),
      n = S.narrow,
      l = n ? 124 : 214 * S.f,
      top = n ? 34 : 104,
      h = Math.min((q.h - top - (n ? 0 : 10)) / Q.length, n ? 30 : 58 * S.f);
    return { x: q.x + l, y: q.y + top + (q.h - top - h * Q.length) / 2, w: q.w - l - 4, h, l, n };
  };
  const bars = () => {
    const c = box(),
      k = c.w / all,
      H = c.n ? 10 : 20 * S.f;
    return Q.flatMap((q, i) => {
      let x = c.x + c.w - (q.learn + q.choose + q.test) * k;
      return [
        [q.learn, i === hot ? '#6d7078' : '#4a4d54'],
        [q.choose, '#6a57a6'],
        [q.test, MACHINE],
      ].map(([n, color]) => {
        const r = { x, y: c.y + (i + 0.5) * c.h - H / 2, w: Math.max(1.5, n * k - 1.5), h: H, color, i };
        x += n * k;
        return r;
      });
    });
  };
  return {
    a: 0,
    dim: 0.1,
    columns: bars,
    enter(settled) {
      if (settled) t0 = -1e9;
      else if (!seen) t0 = performance.now() + 300;
      seen = true;
      S.wake();
    },
    move(x, y) {
      const c = box(),
        i = Math.floor((y - c.y) / c.h);
      hot = i >= 0 && i < Q.length && x > c.x - c.l && x < c.x + c.w ? i : -1;
      const q = Q[hot];
      tip(
        q
          ? `<b>${q.name}, ${q.season}</b><br>learns from ${q.from}<br>chooses from ${q.val}<br>is tested from ${q.exam}<br>to ${q.to}`
          : '',
        x,
        y,
      );
      S.wake();
    },
    away() {
      hot = -1;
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
      const c = box(),
        u = calm ? 1 : clamp((now - t0) / 2100, 0, 1),
        k = c.w / all,
        size = c.n ? 12.5 : 15.5 * S.f;
      S.caption(
        g,
        el,
        c.n ? 'Weeks, the exam is always last' : 'The weeks of each city. The exam always comes last',
        '',
        1,
        c.y - (c.n ? 26 : 74),
      );
      g.textBaseline = 'middle';
      if (!S.held)
        for (const b of bars()) {
          const first = c.x + c.w - (Q[b.i].learn + Q[b.i].choose + Q[b.i].test) * k,
            stop = mix(first, c.x + c.w, ease(clamp(u * 1.8 - (b.i / Q.length) * 0.8, 0, 1)));
          g.fillStyle = b.color;
          if (stop > b.x) g.fillRect(b.x, b.y, Math.min(b.w, stop - b.x), b.h);
        }
      Q.forEach((q, i) => {
        const y = c.y + i * c.h;
        g.textAlign = 'left';
        g.font = `600 ${c.n ? 13 : 17 * S.f}px ${FONT}`;
        g.fillStyle = '#fff';
        g.fillText(q.name, c.x - c.l, y + c.h / 2);
        g.font = `400 ${c.n ? 12 : size}px ${FONT}`;
        g.fillStyle = '#93959b';
        g.fillText(
          c.n ? q.season.replace('early ', '') : q.season,
          c.x - c.l + (c.n ? 74 : 108 * S.f),
          y + c.h / 2 + 1,
        );
      });
      if (u >= 1 && !c.n) {
        // what the colours mean, above the first row
        const q = Q.find(q => q.learn + q.choose + q.test === all),
          end = c.x + c.w,
          y = c.y - 14 * S.f;
        g.font = `500 ${size}px ${FONT}`;
        g.textAlign = 'left';
        g.fillStyle = '#c9c9c6';
        g.fillText('learns', end - (q.learn + q.choose + q.test) * k, y);
        g.textAlign = 'right';
        g.fillText('chooses', end - Math.max(q.test * k, g.measureText('exam').width) - 10, y);
        g.fillStyle = '#fff';
        g.fillText('exam', end, y);
      }
      return u < 1;
    },
  };
}

/** Methods from the simplest to the largest, and every city as a line. */
export function contest(S, D) {
  const el = $('#contest'),
    { names, short, cities } = D.contest,
    end = names.length - 1,
    color = { Tartu: REAL, Helsinki: '#b4b7bd', Oslo: '#8f9299', Bergen: '#7b7e86', Trondheim: '#686b73' };
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [-0.25, end + 1.3],
      y: [20, 82],
      xs: [...Array(end + 2).keys()],
      yt: percents(20, 80, 10),
      xt: n => [...(n ? short : names), n ? 'best' : 'the best\npossible'].map((q, i) => [i, q]),
      cuts: [end + 0.5],
      lines: cities.toReversed().flatMap(([name, v, best]) => [
        {
          name,
          color: color[name],
          w: name === 'Tartu' ? 4.2 : 3.2,
          parts: [v.map((q, i) => [i, q])],
          dots: true,
          at: name === 'Tartu' ? [0, v[0]] : [end - 1, Math.max(v[end - 1], v[end])],
          off: [name === 'Tartu' ? -6 : 6, -20],
          offn: [name === 'Tartu' ? -4 : 0, name === 'Trondheim' ? 15 : -14],
        },
        {
          name: '',
          color: color[name],
          w: 1.4,
          dash: [3, 6],
          parts: [
            [
              [end, v[end]],
              [end + 1, best],
            ],
          ],
          dots: true,
        },
      ]),
    }),
    {
      text: S.narrow
        ? 'Explained, from simple to complex'
        : 'Ups and downs explained one day ahead, from the simplest method to the largest',
      read: i =>
        `<b>${[...names, 'The best possible'][i].replace('\n', ' ')}</b><br>${cities.map(([name, v, best]) => `${name} ${num(i > end ? best : v[i], 1)}%`).join('<br>')}`,
    },
  );
}

/** What the street details take off the error of the same network. */
export const hidden = ranges('hidden', D => ({
  rows: D.hidden,
  x: [-1, 5],
  step: 1,
  digits: 1,
  zero: 'nothing',
  text: 'Error removed by the street details, for stands that have a past',
  short: 'Error removed by the street details',
  color: q => (q[0] === 'Tartu' ? REAL : '#b4b7bd'),
  read: ([name, v, lo, hi, season]) =>
    `<b>${name}, ${season}</b><br>${signed(v, 2)}% of the error<br>likely ${signed(lo, 2)} to ${signed(hi, 2)}%`,
}));

/** A rule that only streets explain, and how much of it was found. */
export const blind = columns('blind', D => ({
  v: D.blind.map(q => q[2]),
  range: D.blind.map(q => [q[3], q[4]]),
  mark: [0, 1, 2],
  color: i => (i ? MACHINE : '#6d7078'),
  say: v => `${num(v)}%`,
  yt: percents(0, 100, 20),
  text: 'Part of my rule that was found, in Bergen',
  names: n => D.blind.map(q => q[n ? 1 : 0]),
  read: i =>
    `<b>${D.blind[i][0].replace('\n', ' ')}</b><br>${num(D.blind[i][2])}% of the rule<br>likely ${num(D.blind[i][3])} to ${num(D.blind[i][4])}%`,
}));

/** Cities as rows, pieces of knowledge as columns, and a circle as large as what a piece adds. */
export function pieces(S, D) {
  const el = $('#pieces'),
    { names, short, cities } = D.pieces,
    most = Math.max(...cities.flatMap(q => q[2].map(Math.abs)));
  let hot = null,
    t0 = 0,
    seen = false;
  const box = () => {
    const q = S.room(el),
      n = S.narrow,
      l = n ? 92 : 210 * S.f,
      r = 0,
      top = n ? 62 : 118 * S.f,
      w = Math.min((q.w - l - r) / names.length, 210 * S.f),
      h = Math.min((q.h - top) / cities.length, n ? 58 : 118 * S.f);
    return { x: q.x + l, y: q.y + top + (q.h - top - h * cities.length) / 2, w, h, l, n, beside: n || h < 84 * S.f };
  };
  const R = (v, b) => Math.sqrt(Math.abs(v) / most) * Math.min(b.w * (b.beside ? 0.26 : 0.42), b.h * 0.47);
  return {
    a: 0,
    dim: 0.1,
    enter() {
      if (!seen) t0 = performance.now() + 300;
      seen = true;
      S.wake();
    },
    move(x, y) {
      const b = box(),
        i = Math.floor((y - b.y) / b.h),
        j = Math.floor((x - b.x) / b.w);
      hot = i >= 0 && i < cities.length && j >= 0 && j < names.length ? [i, j] : null;
      tip(
        hot
          ? `<b>${cities[i][0]}, ${names[j].replace('\n', ' ').toLowerCase()}</b><br>${signed(cities[i][2][j], 1)} points explained`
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
      const b = box(),
        u = calm ? 1 : clamp((now - t0) / 1700, 0, 1),
        size = b.n ? 12.5 : 15.5 * S.f;
      S.caption(
        g,
        el,
        b.n
          ? 'Points that each piece adds'
          : 'Points of the ups and downs that each piece of knowledge adds, one day ahead',
        '',
        1,
        b.y - (b.n ? 42 : 86 * S.f),
      );
      g.textBaseline = 'middle';
      g.textAlign = 'center';
      g.font = `400 ${size}px ${FONT}`;
      g.fillStyle = '#93959b';
      (b.n ? short : names).forEach((q, j) =>
        q
          .split('\n')
          .forEach((s, i, all) =>
            g.fillText(s, b.x + (j + 0.5) * b.w, b.y - (b.n ? 14 : 26 * S.f) + (i - all.length + 1) * size * 1.2),
          ),
      );
      cities.forEach(([name, habit, v], i) => {
        const y = b.y + (i + 0.5) * b.h;
        g.beginPath();
        g.moveTo(b.x - b.l, Math.round(b.y + i * b.h) + 0.5);
        g.lineTo(b.x + names.length * b.w, Math.round(b.y + i * b.h) + 0.5);
        g.strokeStyle = '#1f2125';
        g.lineWidth = 1;
        g.stroke();
        g.textAlign = 'left';
        g.font = `600 ${b.n ? 14 : 18 * S.f}px ${FONT}`;
        g.fillStyle = '#fff';
        g.fillText(name, b.x - b.l, y - (b.n ? 7 : 11 * S.f));
        g.font = `400 ${b.n ? 12 : 14.5 * S.f}px ${FONT}`;
        g.fillStyle = '#93959b';
        g.fillText(
          b.n ? `habit ${num(habit)}%` : `the habit alone ${num(habit)}%`,
          b.x - b.l,
          y + (b.n ? 9 : 12 * S.f),
        );
        v.forEach((q, j) => {
          const e = ease(clamp(u * 2 - ((i + j) / (cities.length + names.length)) * 1.1, 0, 1)),
            r = R(q, b) * e,
            x = b.x + (j + (b.beside ? 0.36 : 0.5)) * b.w,
            on = hot?.[0] === i && hot[1] === j,
            c = on ? YOU : q < 0 ? LESS : MACHINE;
          if (r > 0.4) {
            g.save();
            g.globalAlpha *= q < 0 ? 0.25 : 0.85;
            S.dot(g, x, y, r, c);
            g.restore();
            if (q < 0) S.ring(g, x, y, r, c, 1.8);
          }
          if (e >= 1) {
            const text = points(q),
              inside = !b.beside && r > 26 * S.f;
            g.font = `600 ${b.n ? 12 : 16 * S.f}px ${FONT}`;
            g.textAlign = b.beside ? 'left' : 'center';
            g.lineJoin = 'round';
            g.lineWidth = 4;
            g.strokeStyle = '#000';
            const X = b.beside ? x + r + (b.n ? 4 : 8) : x,
              Y = b.beside || inside ? y : y + r + 14 * S.f;
            if (!inside) g.strokeText(text, X, Y);
            g.fillStyle = inside && q > 0 ? '#000' : '#fff';
            g.fillText(text, X, Y);
          }
        });
      });
      return u < 1;
    },
  };
}

/** How well a stand can be guessed that has no past, from its surroundings and then with its streets. */
export function fresh(S, D) {
  const el = $('#fresh'),
    Q = D.fresh,
    xs = Q.flatMap((_, i) => [i - 0.2, i + 0.2]);
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [-0.6, Q.length - 0.4],
      y: [0, 86],
      xs,
      wide: 0.5,
      yt: percents(0, 80, 20),
      xt: Q.map((q, i) => [i, q[0]]),
      cols: Q.flatMap(([, a, b], i) => [
        [i - 0.2, a, '#6d7078'],
        [i + 0.2, b, MACHINE],
      ]),
      notes: Q.map(([, a, b, add], i) => [i, Math.max(a, b), signed(add, 1)]),
    }),
    {
      text: S.narrow
        ? 'Explained without a past, grey without streets'
        : 'Differences explained between stands without a past. Violet also knows the streets',
      read: i => {
        const [name, a, b, add, lo, hi] = Q[Math.floor(i / 2)];
        return `<b>${name}</b><br>surroundings ${num(a, 1)}%<br>with the streets ${num(b, 1)}%<br>${signed(add, 1)} points, likely ${signed(lo, 1)} to ${signed(hi, 1)}`;
      },
    },
  );
}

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
