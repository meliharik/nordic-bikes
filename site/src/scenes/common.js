import {
  $,
  dec,
  Line,
  YOU,
  MACHINE,
  REAL,
  GREY,
  calm,
  clamp,
  mix,
  out,
  ease,
  num,
  hhmm,
  tip,
  WEEK,
  MONTH,
} from '../lib.js';
import { Chart, nice } from '../chart.js';

/** A GPS track: seconds since the start, metres east and north. */
export function track(s) {
  const q = dec(s),
    n = q.length / 3,
    t = [],
    x = [],
    y = [];
  let a = 0,
    b = 0,
    c = 0;
  for (let i = 0; i < n; i++) {
    a += q[3 * i];
    b += q[3 * i + 1];
    c += q[3 * i + 2];
    t.push(a * 2);
    x.push(b);
    y.push(c);
  }
  return { t, x, y, T: a * 2 };
}

/** A scene that is a chart: it draws itself once and then waits for the pointer. */
export function chart(S, el, c, { text, read, legend }) {
  let t0 = 0,
    seen = false;
  return {
    a: 0,
    dim: 0.13,
    columns: c.o.cols && (() => c.columns()),
    dots: (c.o.points || c.o.lines) && (() => c.dots()),
    enter(settled) {
      if (settled)
        t0 = c.o.cols || c.o.points ? -1e9 : performance.now() + 1100; // lines wait for the point they begin with
      else if (!seen) t0 = performance.now() + 300;
      seen = true;
      S.wake();
    },
    leave() {
      this.away();
    },
    move(x, y) {
      const i = c.move(x, y);
      tip(i < 0 ? '' : read(i), x, y);
      S.wake();
    },
    away() {
      c.i = -1;
      tip();
      S.wake();
    },
    click(x, y) {
      this.move(x, y);
    },
    draw(g, now) {
      const u = calm ? 1 : clamp((now - t0) / 1700, 0, 1);
      c.draw(g, ease(u));
      S.caption(g, el, text, '', 1, c.b.y - (S.narrow ? 32 : legend ? 52 : 34) - (c.o.top ? (S.narrow ? 26 : 46) : 0));
      if (legend) {
        let x = c.b.x;
        for (const l of c.o.lines.toReversed())
          x += c.name(g, l.name, x, c.b.y - (S.narrow ? 12 : 18), l.color, S.narrow ? 14 : 15 * S.f) + 24;
      }
      return u < 1;
    },
  };
}
const hh = h => `${h % 24}:00`,
  pct = (v, d = 0) => `${v < 0 ? '−' : v > 0 ? '+' : ''}${num(Math.abs(v), d)}%`;

/* ================================================================ one day of all bikes */
export function day(S, D) {
  const el = $('#day'),
    Q = D.day,
    A = Q.from ?? 5 * 3600,
    B = Q.to ?? 24.6 * 3600,
    SPEED = (B - A) / 62e3,
    g = S.light,
    play = $('#play'),
    scrub = $('#scrub');
  const rides = [];
  if (Q.lines) {
    const L = [],
      w = i => L[i] || (L[i] = Line.read(Q.lines[i], Q.grid));
    for (let i = 0; i < Q.rides.length; i += 3) {
      const k = Q.rides[i + 2];
      rides.push({
        t: Q.rides[i] * 10,
        d: Q.rides[i + 1] * 10,
        get line() {
          return w(k);
        },
      });
    }
  } else
    for (const [t, d, p] of Q.rides)
      if (t * 10 >= A - 600) {
        let l;
        rides.push({
          t: t * 10,
          d: d * 10,
          get line() {
            return l || (l = Line.read(p));
          },
        });
      }
  const strong = clamp(3000 / rides.length, 0.45, 1) * 0.13 * (S.narrow ? 0.65 : 1);
  let t = Q.start ?? 8.4 * 3600,
    on = !calm,
    rest = 0,
    lit = null,
    drag = false;
  const hist =
      Q.hist ||
      (() => {
        const h = new Array(Math.ceil((B - A) / 900)).fill(0);
        for (const r of rides) if (r.t >= A) h[Math.min(h.length - 1, Math.floor((r.t - A) / 900))]++;
        return h;
      })(),
    top = Math.max(...hist);
  $('#dayhist').innerHTML = hist
    .map(
      (v, i) =>
        `<rect x="${((i + 0.12) / hist.length) * 400}" width="${(0.76 / hist.length) * 400}" y="${60 - (v / top) * 58}" height="${(v / top) * 58}" fill="#8a8d93"/>`,
    )
    .join('');
  const mark = () => {
    play.classList.toggle('off', !on);
    play.setAttribute('aria-label', on ? 'Pause' : 'Play');
  };
  const stroke = (r, a, b) => {
    const l = r.line,
      u = clamp((a - r.t) / r.d, 0, 1),
      v = clamp((b - r.t) / r.d, 0, 1);
    if (v > u) {
      g.beginPath();
      l.trace(g, S, u * l.L, v * l.L);
      g.stroke();
    }
  };
  const pen = () => {
    g.setTransform(S.dpr, 0, 0, S.dpr, 0, 0);
    g.globalCompositeOperation = 'lighter';
    g.lineJoin = g.lineCap = 'round';
    g.strokeStyle = `rgba(214,222,236,${strong})`;
    g.lineWidth = S.narrow ? 1.1 : 1.5;
  };
  const add = (a, b) => {
    pen();
    for (const r of rides) {
      if (r.t > b) break;
      if (r.t + r.d > a) stroke(r, a, b);
    }
  };
  const clear = () => {
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalCompositeOperation = 'source-over';
    g.clearRect(0, 0, g.canvas.width, g.canvas.height);
    lit = A - 7200;
  };
  const frame = () => {
    const q = S.room(el);
    if (!S.narrow) q.h -= 96;
    else {
      q.y += 78;
      q.h -= 70;
    }
    return S.fit(S.inner, q, 0.3, 6);
  };
  play.onclick = () => {
    on = !on;
    mark();
    S.wake();
  };
  scrub.oninput = () => {
    const v = A + (scrub.value / 1000) * (B - A);
    if (v < t && !drag) {
      drag = true;
      setTimeout(() => {
        drag = false;
        lit = null;
        S.wake();
      }, 60);
    }
    t = v;
    S.wake();
  };
  return {
    a: 0,
    enter() {
      S.fly(frame(), 1000);
      g.canvas.style.transition = 'opacity .8s';
      lit = null;
      mark();
    },
    leave() {
      g.canvas.style.opacity = 0;
    },
    view: frame,
    look() {
      S.fly(frame(), 0);
      lit = null;
    },
    draw(f, now, dt) {
      if (S.now !== this) return false;
      if (S.flying) return true;
      if (lit === null) {
        clear();
        g.canvas.style.opacity = 1;
      }
      const late = t - lit > SPEED * 200; // the streets that were ridden before now appear bit by bit, not in one slow step
      if (late) {
        const to = calm ? t : Math.min(t, lit + (t - A + 7200) / 28);
        add(lit, to);
        lit = to;
      } else if (on) {
        if (t < B) {
          t = Math.min(B, t + dt * SPEED);
          add(lit, t);
          lit = t;
        } else if ((rest += dt) > 4000) {
          rest = 0;
          t = A;
          lit = null;
        }
      } else if (lit < t) {
        add(lit, t);
        lit = t;
      }
      let n = 0;
      const m = Math.max(A, Math.min(t, lit)),
        real = Q.out?.[clamp(Math.round((m - A) / 300), 0, Q.out.length - 1)]; // the clock runs with the light
      for (const r of rides) {
        if (r.t > t) break;
        if (r.t + r.d > t) {
          n++;
          const l = r.line,
            p = l.at(((t - r.t) / r.d) * l.L);
          S.dot(f, S.X(p[0]), S.Y(p[1]), S.narrow ? 1.6 : 2.1, '#fff');
        }
      }
      $('#time').textContent = hhmm(Math.floor(m / 300) * 300);
      $('#out').textContent = `${real ?? n} on the way`;
      const v = ((t - A) / (B - A)) * 1000;
      if (document.activeElement !== scrub || on) scrub.value = v;
      scrub.style.setProperty('--p', v / 10 + '%');
      return on || late || lit === null;
    },
  };
}

/* ================================================================ when */
export function years(S, D) {
  const el = $('#years'),
    M = D.months,
    y0 = M[0][0],
    last = M.at(-1),
    x = (y, m) => (y - y0) * 12 + m - 1,
    top = Math.max(...M.map(m => m[2])),
    hi = M.findIndex(m => m[2] === top),
    xs = M.map(([y, m]) => x(y, m)),
    [y, yt] = nice(top),
    Y = [...Array(last[0] - y0 + 1)].map((_, i) => y0 + i);
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [Math.min(...xs) - 1, x(last[0], 12) + 0.6],
      y: [0, y],
      xs,
      yt,
      xt: n => Y.filter((_, i) => !n || Y.length < 7 || i % 2 === 0).map(q => [x(q, 6.5), String(q)]),
      cuts: Y.slice(1).map(q => x(q, 0.5)),
      cols: M.map(([, , v], i) => [xs[i], v, i === hi ? '#fff' : '#6d7078']),
      notes: [[xs[hi], top, num(top)]],
    }),
    {
      text: 'Rides a day, month by month',
      read: i => `<b>${MONTH[M[i][1] - 1]} ${M[i][0]}</b><br>${num(M[i][2])} rides a day`,
    },
  );
}

export function months(S, D) {
  const el = $('#months'),
    T = D.typical,
    v = T.map(q => q[1]),
    hi = v.indexOf(Math.max(...v)),
    lo = v.indexOf(Math.min(...v)),
    [y, yt] = nice(v[hi]),
    [a, b] = D.typicalyears;
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [-0.6, T.length - 0.4],
      y: [0, y],
      xs: T.map((_, i) => i),
      yt,
      xt: n => T.map(([m], i) => [i, MONTH[m - 1].slice(0, n && T.length > 9 ? 1 : 3)]),
      cols: v.map((q, i) => [i, q, i === hi || i === lo ? '#fff' : '#6d7078']),
      notes: [
        [hi, v[hi], num(v[hi])],
        [lo, v[lo], num(v[lo])],
      ],
    }),
    {
      text: `Rides a day in each month, average of ${a} to ${b}`,
      read: i => `<b>${MONTH[T[i][0] - 1]}</b><br>${num(v[i])} rides a day`,
    },
  );
}

export function hours(S, D) {
  const el = $('#hours'),
    xs = [...Array(20)].map((_, i) => i + 5),
    of = c => xs.map(h => [h, D.hours[c][h % 24]]),
    a = of('workday'),
    b = of('weekend'),
    P = D.hoursat || { workday: [11, -112, -22, -92, -18], weekend: [12.2, -34, 30] };
  const [y, yt] = nice(Math.max(...a.map(p => p[1]), ...b.map(p => p[1]))),
    at = (l, x) => {
      const i = Math.floor(x),
        f = x - i;
      return [mix(l[i][0], l[i + 1][0], f), mix(l[i][1], l[i + 1][1], f)];
    };
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [5, 24],
      y: [0, y],
      xs,
      yt,
      xt: n =>
        (n ? [6, 12, 18, 24] : [6, 9, 12, 15, 18, 21, 24]).map(h => [h, h < 24 ? hh(h) : n ? '24:00' : 'midnight']),
      lines: [
        { name: 'Weekend', color: GREY, w: 3, parts: [b], at: at(b, P.weekend[0]), off: P.weekend.slice(1, 3) },
        {
          name: 'Workday',
          color: REAL,
          w: 4,
          parts: [a],
          fill: 'rgba(255,255,255,.05)',
          at: at(a, P.workday[0]),
          off: P.workday.slice(1, 3),
          offn: P.workday.slice(3, 5),
        },
      ],
    }),
    {
      text: 'Rides starting in each hour of an average day',
      read: i =>
        `<b>${hh(xs[i])} to ${hh(xs[i] + 1)}</b><br>Workday ${num(a[i][1])} rides<br>Weekend ${num(b[i][1])} rides`,
    },
  );
}

/* ================================================================ the rides */
export function length(S, D) {
  const el = $('#length'),
    n = D.minutes,
    share = n.reduce((a, b) => a + b, 0) < 101,
    all = share ? 100 : n.reduce((a, b) => a + b, 0),
    top = Math.max(...n),
    xs = n.map((_, i) => i * 2 + 1),
    F = D.mean,
    END = n.length * 2,
    [y, yt] = nice(top * 1.02);
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [0, END],
      y: [0, y],
      xs,
      wide: 2,
      yt: yt.map(([v, t]) => [v, share ? `${v}%` : t]),
      xt: c =>
        [...Array(20)]
          .map((_, i) => i * (c ? 30 : 15))
          .filter(v => v <= END)
          .map(v => [v, !v || (c && v === END) ? String(v) : `${v} min`]),
      cols: n.map((v, i) => [xs[i], v, '#6d7078']),
      marks: [
        [F[1], `Half are over, ${num(F[1])} min`, 6],
        [F[0], `Average, ${num(F[0])} min`, 44],
      ],
    }),
    {
      text: 'Rides by length, two minutes a column',
      read: i =>
        `<b>${i * 2} to ${i * 2 + 2} minutes</b><br>${share ? '' : num(n[i]) + ' rides, '}${num((n[i] / all) * 100, 1)}%${share ? ' of all rides' : ''}`,
    },
  );
}

/** Two lines over the same axis, an old one and a new one. */
export const pair = (id, make) => (S, D) => {
  const el = $('#' + id),
    o = make(D, S),
    [a, b] = o.lines,
    top = Math.max(...a.p.map(p => p[1]), ...b.p.map(p => p[1])),
    [y, yt] = o.y ? [o.y[1], o.yt] : nice(top);
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: o.x,
      y: o.y || [0, y],
      xs: b.p.map(p => p[0]),
      yt: o.unit ? yt.map(([v, t]) => [v, t + o.unit]) : yt,
      xt: o.xt,
      cuts: o.cuts,
      marks: o.marks,
      lines: [
        { name: a.name, color: GREY, w: 3, parts: [a.p], at: a.at, off: a.off, offn: a.offn, dots: o.dots },
        {
          name: b.name,
          color: REAL,
          w: 4,
          parts: [b.p],
          fill: o.fill === false ? null : 'rgba(255,255,255,.05)',
          at: b.at,
          off: b.off,
          offn: b.offn,
          dots: o.dots,
        },
      ],
    }),
    { text: o.text, legend: o.legend, read: i => o.read(a.p[i], b.p[i]) },
  );
};

/** Columns with names under them, up or down from zero. */
export const columns = (id, make) => (S, D) => {
  const el = $('#' + id),
    o = make(D, S),
    v = o.v,
    low = Math.min(0, ...v, ...(o.range || []).map(r => r[0])),
    top = Math.max(0, ...v, ...(o.range || []).map(r => r[1])),
    [y, yt] = low < 0 ? [Math.ceil(-low / 10) * 10 * 1.06, []] : nice(top * 1.04),
    hi = o.mark ?? [];
  if (low < 0) for (let k = 0; k <= -low + 10; k += o.step || 20) yt.push([-k, k ? pct(-k) : 'same']);
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [-0.6, v.length - 0.4],
      y: low < 0 ? [-y, top] : [0, y],
      xs: v.map((_, i) => i),
      yt: o.yt || yt,
      xt: n => o.names(n).map((t, i) => [i, t]),
      top: low < 0,
      cols: v.map((q, i) => [i, q, o.color?.(i) || (hi.includes(i) ? '#fff' : '#6d7078')]),
      range: o.range?.map((r, i) => [i, ...r]),
      notes: v
        .map((q, i) =>
          o.label === false && !(o.tell || hi).includes(i)
            ? null
            : [i, o.range ? o.range[i][q < 0 ? 0 : 1] : q, o.say ? o.say(q) : num(q)],
        )
        .filter(Boolean),
    }),
    { text: o.text, read: o.read },
  );
};

/** How much riding is left at each temperature, compared with 15 degrees. */
export function weather(S, D) {
  const el = $('#weather'),
    T = D.temp,
    xs = T.map(p => p[0]),
    lo = Math.min(...T.map(p => p[2])),
    hi = Math.max(...T.map(p => p[3])),
    a = Math.floor(lo / 20) * 20,
    b = Math.ceil(hi / 10) * 10,
    yt = [];
  for (let v = a; v <= b; v += 20) yt.push([v, v ? pct(v) : 'same']);
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [Math.max(-10, xs[0]), Math.min(25, xs.at(-1))],
      y: [a, b],
      xs,
      yt,
      xt: [-10, -5, 0, 5, 10, 15, 20, 25]
        .filter(v => v >= Math.max(-10, xs[0]) && v <= xs.at(-1) + 0.3)
        .map(v => [v, `${v < 0 ? '−' : ''}${Math.abs(v)}°`]),
      band: T.map(([x, , l, h]) => [x, l, h]),
      lines: [{ name: '', color: REAL, w: 4, parts: [T.map(p => [p[0], p[1]])] }],
    }),
    {
      text: 'Rides at each temperature, compared with 15 degrees',
      read: i =>
        `<b>${num(xs[i])} degrees</b><br>${Math.abs(T[i][1]) < 0.5 ? 'as many rides as at 15' : `${num(Math.abs(T[i][1]))}% ${T[i][1] < 0 ? 'fewer' : 'more'} rides than at 15`}`,
    },
  );
}

/** Every stand by its height and by how many bikes it wins or loses. */
export function balance(S, D) {
  const el = $('#balance'),
    P = D.balance.dots,
    [z, k] = D.balance.line,
    top = Math.max(...P.map(p => p[0])),
    m = Math.ceil(Math.max(...P.map(p => Math.abs(p[1]))) / 10) * 10,
    x1 = top * 1.02,
    step = top > 90 ? 25 : top > 40 ? 20 : 10,
    xt = [];
  for (let v = 0; v <= top; v += step) xt.push([v, v ? `${v} m` : 'sea']);
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [0, x1],
      y: [-m, m],
      xs: [],
      yt: [-1, -0.5, 0, 0.5, 1].map(f => [f * m, f ? `${f < 0 ? '−' : '+'}${num(Math.abs(f * m))}` : 'even']),
      xt,
      points: P,
      lines: [
        {
          name: '',
          color: REAL,
          w: 3,
          parts: [
            [
              [0, z],
              [x1, z + (k * x1) / 10],
            ],
          ],
        },
      ],
    }),
    {
      text: S.narrow
        ? 'Bikes won or lost of 100, by height'
        : 'Bikes won or lost, of 100 that come or go. Every dot is a stand, by its height above the sea',
      read: i =>
        `<b>${P[i][2]}</b><br>${num(P[i][0])} m high<br>${Math.abs(P[i][1]) < 0.5 ? 'as many bikes come as go' : `${num(Math.abs(P[i][1]))} of 100 bikes ${P[i][1] > 0 ? 'won' : 'lost'}`}`,
    },
  );
}

/* ================================================================ the city */
/** Two circles that say how many rides a size means. */
function sizes(S, g, el, most, R) {
  if (S.flying) return;
  const e = Math.pow(10, Math.floor(Math.log10(most))),
    top = [5, 2, 1].map(k => k * e).find(v => v <= most * 0.8) || e / 2,
    q = S.room(el),
    r = R(top),
    x = q.x + q.w - r - 6,
    y = q.y + q.h - 58 * S.f;
  g.save();
  S.dot(g, x, y - r, r + 5, 'rgba(0,0,0,.8)');
  for (const v of [top, top / 5]) {
    const k = R(v);
    S.ring(g, x, y - k, k, '#93959b', 1.4);
    S.label(g, num(v, v < 1 ? 1 : 0), x - r - 10, y - (v === top ? 2 * r - 6 : 6), {
      size: 14 * S.f,
      color: '#c9c9c6',
      align: 'right',
    });
  }
  S.label(g, 'rides a day', x + r, y + 14 * S.f, { size: 14 * S.f, color: '#c9c9c6', align: 'right' });
  g.restore();
}

export function stands(S, D) {
  const el = $('#stands'),
    T = S.stands,
    order =
      D.order ||
      T.map((_, i) => i)
        .filter(i => !S.skip.has(i))
        .sort((a, b) => T[b].n - T[a].n),
    rows = [...$('#top').children],
    low = $('#low')?.firstElementChild,
    last = D.low ?? order.findLast(k => T[k].n > 1);
  const most = T[order[0]].n,
    big = clamp(32 * Math.sqrt(70 / order.length), 17, 32) * (order.length > 200 ? 1.15 : 1);
  let hot = -1,
    t0 = 0,
    seen = false;
  const R = s => Math.sqrt(s.n / most) * big * (S.narrow ? 0.6 : S.f),
    frame = () => S.fit(S.inner, S.room(el), 0.3, S.narrow ? 14 : 30);
  const set = k => {
    if (hot === k) return;
    hot = k;
    rows.forEach((r, i) => r.classList.toggle('on', order[i] === k));
    low?.classList.toggle('on', k === last);
    S.wake();
  };
  rows.forEach((r, i) => {
    r.onpointerenter = () => set(order[i]);
    r.onpointerleave = () => set(-1);
  });
  if (low) {
    low.onpointerenter = () => set(last);
    low.onpointerleave = () => set(-1);
  }
  return {
    a: 0,
    dim: 0.8,
    enter(settled) {
      if (settled) t0 = -1e9;
      else if (!seen) t0 = performance.now() + 500;
      seen = true;
      S.fly(frame());
    },
    dots: () =>
      order.map((k, i) => ({
        x: S.X(T[k].x),
        y: S.Y(T[k].y),
        r: R(T[k]),
        fill: i < 10 ? 'rgba(255,255,255,.34)' : 'rgba(255,255,255,.1)',
        ring: i < 10 ? '#fff' : 'rgba(255,255,255,.42)',
        line: i < 10 ? 2 : 1.2,
        plain: i >= 150, // enough pieces, the others simply appear
      })),
    look: now => S.fly(frame(), now === true ? 0 : 900),
    move(x, y) {
      let b = -1,
        d = 40;
      order.forEach((k, i) => {
        const q = Math.max(0, Math.hypot(S.X(T[k].x) - x, S.Y(T[k].y) - y) - R(T[k]) * 0.6);
        if (q < d) {
          d = q;
          b = i;
        }
      });
      if (b < 0) return this.away();
      const s = T[order[b]];
      set(order[b]);
      tip(`<b>${s.name}</b><br>${num(s.n, s.n < 3 ? 1 : 0)} rides a day, number ${b + 1}`, x, y);
    },
    away() {
      set(-1);
      tip();
    },
    leave() {
      this.away();
    },
    click(x, y) {
      this.move(x, y);
    },
    draw(g, now) {
      const q = Math.min(16, 1100 / order.length),
        u = i => (calm ? 1 : out(clamp((now - t0 - i * q) / 700, 0, 1)));
      for (let i = order.length - 1; i >= 0; i--) {
        const k = order[i],
          s = T[k],
          r = R(s) * u(i),
          x = S.X(s.x),
          y = S.Y(s.y),
          ten = i < 10;
        if (r <= 0 || (S.held && k !== hot)) continue;
        S.dot(g, x, y, r, k === hot ? 'rgba(255,178,36,.4)' : ten ? 'rgba(255,255,255,.34)' : 'rgba(255,255,255,.1)');
        S.ring(g, x, y, r, k === hot ? YOU : ten ? '#fff' : 'rgba(255,255,255,.42)', ten || k === hot ? 2 : 1.2);
      }
      if (now - t0 > 700 || calm) {
        const avoid = order.slice(0, 26).map(k => [S.X(T[k].x), S.Y(T[k].y), R(T[k]), 0.4]),
          names = order.slice(0, S.narrow ? 3 : 5);
        if (hot >= 0 && !names.includes(hot)) names.push(hot);
        names.forEach(k =>
          S.tag(g, T[k].name, S.X(T[k].x), S.Y(T[k].y), R(T[k]), { bold: true, avoid, size: S.narrow ? 14 : 16 * S.f }),
        );
      }
      if (!S.held) {
        S.scale(g, el);
        if (!S.narrow) sizes(S, g, el, most, v => Math.sqrt(v / most) * big * S.f);
      }
      return !calm && now - t0 < 2200;
    },
  };
}

export function trips(S, D) {
  const el = $('#trips'),
    T = S.stands,
    P = D.pairs.map(([a, b, n], i) => ({ a: T[a], b: T[b], n, i })),
    top = P[0].n,
    rows = [...$('#pairs').children];
  let hot = -1,
    t0 = 0,
    seen = false;
  const set = k => {
      if (hot === k) return;
      hot = k;
      rows.forEach((r, i) => r.classList.toggle('on', i === k));
      S.wake();
    },
    frame = () =>
      S.fit(
        D.tripview
          ? P.flatMap(p => [
              [p.a.x, p.a.y],
              [p.b.x, p.b.y],
            ])
          : S.inner,
        S.room(el),
        0.3,
        S.narrow ? 14 : 34,
      );
  rows.forEach((r, i) => {
    r.onpointerenter = () => set(i);
    r.onpointerleave = () => set(-1);
  });
  const bend = p => {
      const x = S.X(p.a.x),
        y = S.Y(p.a.y),
        X = S.X(p.b.x),
        Y = S.Y(p.b.y);
      return [x, y, (x + X) / 2 + (Y - y) * 0.16, (y + Y) / 2 - (X - x) * 0.16, X, Y];
    },
    at = ([x, y, u, v, X, Y], t) => {
      const s = 1 - t;
      return [s * s * x + 2 * s * t * u + t * t * X, s * s * y + 2 * s * t * v + t * t * Y];
    };
  return {
    a: 0,
    dim: 0.8,
    enter() {
      if (!seen) {
        seen = true;
        t0 = performance.now() + 500;
      }
      S.fly(frame());
    },
    look: now => S.fly(frame(), now === true ? 0 : 900),
    move(x, y) {
      let k = -1,
        d = 16;
      for (const p of P) {
        const c = bend(p);
        for (let t = 0.08; t < 0.95; t += 0.06) {
          const q = at(c, t),
            e = Math.hypot(q[0] - x, q[1] - y);
          if (e < d) {
            d = e;
            k = p.i;
          }
        }
      }
      if (k < 0) return this.away();
      set(k);
      tip(`<b>${P[k].a.name} and ${P[k].b.name}</b><br>${num(P[k].n)} rides, number ${k + 1}`, x, y);
    },
    away() {
      set(-1);
      tip();
    },
    leave() {
      this.away();
    },
    click(x, y) {
      this.move(x, y);
    },
    draw(g, now) {
      const few = T.length < 120;
      T.forEach((s, k) => {
        if (!S.skip.has(k) && s.n > 0)
          S.dot(g, S.X(s.x), S.Y(s.y), S.narrow ? (few ? 2.4 : 1.5) : few ? 3 : 2.2, few ? '#7d8087' : '#5f6269');
      });
      for (const p of P.toReversed()) {
        // the strongest on top
        const c = bend(p),
          f = p.n / top,
          u = calm ? 1 : ease(clamp((now - t0 - p.i * 14) / 900, 0, 1));
        if (u <= 0) continue;
        g.beginPath();
        g.moveTo(c[0], c[1]);
        for (let i = 1; i <= 24; i++) {
          const q = at(c, (i / 24) * u);
          g.lineTo(q[0], q[1]);
        }
        g.strokeStyle = p.i === hot ? YOU : `rgba(255,255,255,${0.12 + 0.88 * Math.pow(f, 1.3)})`;
        g.lineWidth = (S.narrow ? 0.8 : 1) + (S.narrow ? 4 : 6) * f * f + (p.i === hot ? 1.5 : 0);
        g.stroke();
        if (!calm && u >= 1 && p.i < 24)
          for (const w of [0, 1]) {
            const t = ((now - t0) / (2600 + p.i * 90) + p.i * 0.37 + w * 0.5) % 1,
              q = at(c, w ? 1 - t : t);
            S.dot(g, q[0], q[1], S.narrow ? 1.7 : 2.4, p.i === hot ? YOU : '#fff');
          }
      }
      const p = P[Math.max(0, hot)],
        avoid = [];
      for (const q of P.slice(0, 12)) {
        const c = bend(q);
        for (let t = 0; t <= 1; t += 0.1) avoid.push([...at(c, t), 3]);
      }
      for (const s of [p.a, p.b]) {
        S.dot(g, S.X(s.x), S.Y(s.y), 5.5, hot >= 0 ? YOU : '#fff');
        S.tag(g, s.name, S.X(s.x), S.Y(s.y), 8, { bold: true, avoid, size: S.narrow ? 14 : 16 * S.f });
      }
      S.scale(g, el);
      return !calm && S.now === this;
    },
  };
}

/* ================================================================ the machine */
const SLOT = [
  'workday night',
  'workday morning',
  'workday around noon',
  'workday afternoon',
  'workday evening',
  'weekend night',
  'weekend morning',
  'weekend around noon',
  'weekend afternoon',
  'weekend evening',
];
/** Where will a bike from this stand stop? Violet is the guess, white what riders really did. */
export function dest(S, D) {
  const el = $('#dest'),
    T = S.stands,
    Q = D.dest.map(([o, k, n, q]) => ({ o: T[o], k, n, q: q.map(([d, p, r]) => ({ d: T[d], p, r })) })),
    HOLD = 6200;
  let i = 0,
    t0 = 0,
    first = true;
  const next = () => (first ? i : (i + 1) % Q.length),
    frame = q => {
      const P = [[q.o.x, q.o.y], ...q.q.map(e => [e.d.x, e.d.y])],
        c = P.reduce((a, p) => [a[0] + p[0] / P.length, a[1] + p[1] / P.length], [0, 0]);
      return S.fit([...P, [c[0] - 700, c[1] - 700], [c[0] + 700, c[1] + 700]], S.room(el), 0.3, S.narrow ? 34 : 74);
    },
    look = now => S.fly(frame(Q[i]), now === true ? 0 : 1300),
    R = p => 4 + Math.sqrt(p) * (S.narrow ? 5 : 8 * S.f);
  return {
    a: 0,
    dim: 0.8,
    enter(settled) {
      i = next();
      first = false;
      t0 = performance.now() + (settled ? 1500 : 900);
      look();
    },
    view: () => frame(Q[next()]),
    look,
    move(x, y) {
      const e = Q[i].q.map(e => [Math.hypot(S.X(e.d.x) - x, S.Y(e.d.y) - y), e]).sort((a, b) => a[0] - b[0])[0];
      if (e[0] > 44) return this.away();
      tip(`<b>${e[1].d.name}</b><br>guess ${num(e[1].p)}%<br>real ${num(e[1].r)}%`, x, y);
    },
    away() {
      tip();
    },
    leave() {
      tip();
    },
    click(x, y) {
      this.move(x, y);
    },
    draw(g, now) {
      const live = S.now === this,
        q = Q[i],
        t = calm ? 1e9 : now - t0,
        x = S.X(q.o.x),
        y = S.Y(q.o.y);
      if (live && !calm && t > HOLD) {
        i = (i + 1) % Q.length;
        t0 = now + 900;
        look();
      }
      T.forEach(s => {
        if (s.n > 0) S.dot(g, S.X(s.x), S.Y(s.y), S.narrow ? 1.8 : 2.6, '#5f6269');
      });
      const avoid = [[x, y, 9, 6]];
      q.q.forEach(e => avoid.push([S.X(e.d.x), S.Y(e.d.y), R(Math.max(e.p, e.r)) * 0.8, 1.4]));
      q.q.toReversed().forEach((e, j) => {
        const u = ease(clamp((t - (q.q.length - 1 - j) * 110) / 700, 0, 1)),
          v = ease(clamp((t - 1900) / 700, 0, 1)),
          X = S.X(e.d.x),
          Y = S.Y(e.d.y),
          a = Math.atan2(Y - y, X - x) - 0.5,
          L = Math.hypot(X - x, Y - y);
        if (u <= 0) return;
        g.beginPath();
        g.moveTo(x, y);
        g.quadraticCurveTo(mix(x, x + Math.cos(a) * L * 0.56, 1), mix(y, y + Math.sin(a) * L * 0.56, 1), X, Y);
        g.strokeStyle = `rgba(167,139,255,${0.75 * u})`;
        g.lineWidth = 1 + e.p * 0.22;
        g.stroke();
        g.save();
        g.globalAlpha *= 0.5;
        S.dot(g, X, Y, R(e.p) * u, MACHINE);
        g.restore();
        if (v > 0 && e.r > 0) S.ring(g, X, Y, R(e.r) * v, '#fff', 2.4);
      });
      S.dot(g, x, y, 7, '#fff');
      S.tag(g, q.o.name, x, y, 9, { bold: true, avoid, size: S.narrow ? 14 : 16 * S.f });
      if (t > 500)
        q.q.slice(0, S.narrow ? 2 : 3).forEach(e =>
          S.tag(g, e.d.name, S.X(e.d.x), S.Y(e.d.y), R(Math.max(e.p, e.r)), {
            avoid,
            size: S.narrow ? 13 : 15 * S.f,
          }),
        );
      S.caption(g, el, S.narrow ? 'From here,' : 'Leaving here on a', S.narrow ? SLOT[q.k] : SLOT[q.k]);
      return live && !calm;
    },
  };
}

export function tomorrow(S, D) {
  const el = $('#tomorrow'),
    W = D.week_fc || D.week,
    N = W.hours.length,
    G = N + 1,
    xs = [],
    at = [];
  W.days.forEach((d, i) =>
    W.hours.forEach((h, j) => {
      xs.push(i * G + j);
      at.push([d, h, d.real[j] ?? 0, d.model[j] ?? 0]);
    }),
  );
  const [top, yt] = nice(Math.max(...W.days.flatMap(d => [...d.real, ...d.model]))),
    of = k => W.days.map((d, i) => d[k].map((v, j) => [i * G + j, v]));
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [0, W.days.length * G - 2],
      y: [0, top],
      xs,
      yt,
      xt: n => W.days.map((d, i) => [i * G + (N - 1) / 2, n ? d.day.slice(0, 3) : `${d.day.slice(0, 3)} ${d.date}`]),
      cuts: W.days.slice(1).map((_, i) => (i + 1) * G - 1),
      lines: [
        { name: 'Forecast, one day ahead', color: MACHINE, w: 4, parts: of('model') },
        { name: 'Real', color: REAL, w: 2.4, parts: of('real') },
      ],
    }),
    {
      text: W.stand
        ? `Bikes leaving ${W.stand} each hour, last week of July`
        : `Rides in the whole city each hour, last week of ${W.days.at(-1).month}`,
      legend: true,
      read: i => {
        const [d, h, a, b] = at[i];
        return `<b>${d.day} ${d.date} ${d.month || 'July'}, ${h}:00</b><br>${num(a)} bikes left, forecast ${num(b)}`;
      },
    },
  );
}
