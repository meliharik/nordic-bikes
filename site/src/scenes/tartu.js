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
  overlap,
  say,
  duel,
  tip,
  bicycle,
  WEEK,
} from '../lib.js';
import { Chart } from '../chart.js';
import { chart, track } from './common.js';

/* ================================================================ the bike in the photo */
export function bike(S, D) {
  const el = $('#bike'),
    G = S.streets,
    T = S.stands,
    Q = D.bike,
    g = S.light,
    STEP = 84,
    WAIT = 2600,
    HOLD = 5200;
  const rides = Q.rides.map(([t, o, d, km, p]) => ({ t, o, d, km: km / 100, p })),
    trees = {},
    N = rides.length;
  const line = r => {
    if (r.line !== undefined) return r.line;
    if (r.p) return (r.line = Line.read(r.p));
    if (r.o === r.d) return (r.line = null);
    const n = k => G.near(T[k].x, T[k].y),
      t = trees[r.o] || (trees[r.o] = G.tree(n(r.o)));
    return (r.line = new Line(G.way(t, n(r.d))));
  };
  const time = i =>
    Math.max(
      STEP,
      900 * Math.pow(0.62, i),
      i <= Q.photo - 1 ? 950 * Math.pow(0.5, Q.photo - 1 - i) : 1500 * Math.pow(0.55, i - Q.photo),
    ); // slow at the start and around the photo
  let i = 0,
    u = 0,
    rest = 0,
    km = 0,
    drawn = -1,
    told = false,
    left = false,
    spot = null;
  const pen = () => {
    g.setTransform(S.dpr, 0, 0, S.dpr, 0, 0);
    g.globalCompositeOperation = 'lighter';
    g.lineJoin = g.lineCap = 'round';
    g.strokeStyle = 'rgba(214,222,236,.2)';
    g.lineWidth = S.narrow ? 1.5 : 2.1;
  };
  const wipe = () => {
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalCompositeOperation = 'source-over';
    g.clearRect(0, 0, g.canvas.width, g.canvas.height);
    drawn = -1;
  };
  const settle = k => {
    pen();
    for (; drawn < k;) {
      const l = line(rides[++drawn]);
      if (l) {
        g.beginPath();
        l.trace(g, S);
        g.stroke();
      }
    }
  };
  const frame = () =>
      S.fit(
        S.stands.filter((s, k) => !S.skip.has(k) && Math.hypot(s.x, s.y) < 3100).map(s => [s.x, s.y]),
        S.room(el),
        0.3,
        S.narrow ? 6 : 10,
      ),
    date = t => `${Math.floor(t / 1440) + 1} July`;
  const again = () => {
    i = 0;
    u = rest = km = 0;
    told = false;
    wipe();
  };
  if (calm) {
    i = N - 1;
    u = 1;
    km = rides.reduce((a, r) => a + r.km, 0);
    rest = 1;
  }
  return {
    a: 0,
    dim: 0.85,
    enter() {
      wipe();
      S.fly(frame());
      g.canvas.style.transition = 'opacity .8s';
      g.canvas.style.opacity = 1;
    },
    view() {
      line(rides[0]); // the first search through the streets takes the longest, so it is done before anybody waits for it
      return frame();
    },
    look: now => {
      wipe();
      S.fly(frame(), now === true ? 0 : 900);
    },
    leave() {
      g.canvas.style.opacity = 0;
    },
    draw(f, now, dt) {
      const live = S.now === this;
      if (!live) return false;
      if (S.flying) return true;
      const done = i >= N - 1 && u >= 1;
      settle(done ? N - 1 : i - 1);
      T.forEach((s, k) => {
        if (!S.skip.has(k)) S.dot(f, S.X(s.x), S.Y(s.y), S.narrow ? 1.8 : 2.3, '#70737a');
      });
      if (!calm) {
        if (done) {
          if ((rest += dt) > HOLD) again();
        } else if (i === Q.photo && u === 0 && !told) {
          if ((rest += dt) > WAIT) {
            told = true;
            rest = 0;
          }
        } else {
          u += dt / time(i);
          while (u >= 1 && i < N - 1) {
            km += rides[i].km;
            u -= 1;
            i++;
            if (i === Q.photo) {
              u = 0;
              break;
            }
          }
          if (i >= N - 1 && u >= 1) {
            u = 1;
            km += rides[i].km;
            rest = 0;
          }
        }
      }
      const r = rides[i],
        slow = time(i) > 200;
      for (let b = Math.max(0, i - 5); b < i && !done; b++) {
        const l = line(rides[b]);
        if (!l) continue;
        f.beginPath();
        l.trace(f, S);
        f.strokeStyle = `rgba(255,255,255,${0.85 * (1 - (i - b + u) / 6.5)})`;
        f.lineWidth = S.narrow ? 2 : 2.6;
        f.stroke();
      }
      if (!done) {
        const l = line(r);
        let h = l ? l.at(l.L * ease(u)) : [T[r.o].x, T[r.o].y];
        if (l) {
          f.beginPath();
          l.trace(f, S, 0, l.L * ease(u));
          f.strokeStyle = '#fff';
          f.lineWidth = S.narrow ? 2.4 : 3.2;
          f.stroke();
        }
        const x = S.X(h[0]),
          y = S.Y(h[1]);
        if (spot && Math.abs(x - spot) > 0.6) left = x < spot;
        spot = x;
        if (i === Q.photo && !told) {
          const p = 0.5 + 0.5 * Math.sin(now / 260);
          S.ring(f, x, y, 17 + 7 * p, `rgba(255,178,36,${0.9 - 0.5 * p})`, 2.5);
          S.dot(f, x, y, 6, YOU);
          S.tag(f, 'The photo, 14 July, 16:26', x, y, 22, { bold: true, size: S.narrow ? 14 : 16 * S.f });
        } else if (slow) bicycle(f, x, y - 3, S.narrow ? 30 : 38 * S.f, left);
        else S.dot(f, x, y, S.narrow ? 4 : 5.5, '#fff');
      }
      S.caption(f, el, date(r.t), `${i + (done ? 1 : 0)} ${i + done === 1 ? 'ride' : 'rides'}, ${num(km)} km`);
      return !calm;
    },
  };
}

export function days(S, D) {
  const el = $('#days'),
    n = D.days,
    hi = n.indexOf(Math.max(...n)),
    lo = n.indexOf(Math.min(...n)),
    xs = n.map((_, i) => i);
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [-0.6, 30.6],
      y: [0, 6400],
      xs,
      yt: [
        [0, '0'],
        [2000, '2,000'],
        [4000, '4,000'],
        [6000, '6,000'],
      ],
      xt: c => [0, 7, 14, 21, 28].map(i => [i, c ? `${i + 1}` : `Mon ${i + 1}`]),
      cols: n.map((v, i) => [i, v, i === hi || i === lo ? '#fff' : i % 7 > 4 ? '#43464d' : '#6d7078']),
      notes: [
        [hi, n[hi], num(n[hi])],
        [lo, n[lo], num(n[lo])],
      ],
    }),
    {
      text: 'Rides on each day of July 2019, weekends darker',
      read: i => {
        const [t, r] = D.weather[i];
        return `<b>${WEEK[i % 7]} ${i + 1} July</b><br>${num(n[i])} rides<br>${t} degrees, ${r < 0.5 ? 'dry' : num(r, 1) + ' mm of rain'}`;
      },
    },
  );
}

export function hill(S, D) {
  const el = $('#hill'),
    of = k => D.hill[k].map(([a, b, v]) => [(a + b) / 2, v]),
    range = k => D.hill[k].map(([a, b, , , l, h]) => [(a + b) / 2, l, h]),
    a = of('regular'),
    b = of('electric'),
    xs = a.map(p => p[0]),
    sign = v => (v < 0 ? '−' : '+') + num(Math.abs(v)) + '%',
    say = (name, q) => `${name} ${sign(q[2])}, likely ${sign(q[4])} to ${sign(q[5])}`;
  return chart(
    S,
    el,
    new Chart(S, el, {
      x: [0, 2.75],
      y: [-20, 47],
      xs,
      yt: [
        [-20, '−20%'],
        [-10, '−10%'],
        [0, 'same'],
        [10, '+10%'],
        [20, '+20%'],
        [30, '+30%'],
        [40, '+40%'],
      ],
      xt: [
        [0.02, 'flat'],
        [1, '1 m'],
        [2, '2 m'],
      ],
      lines: [
        {
          name: 'Electric bike',
          color: GREY,
          w: 3.5,
          parts: [b],
          band: range('electric'),
          shade: 'rgba(119,122,128,.3)',
          dots: true,
          at: b[1],
          off: [-24, 34],
        },
        {
          name: 'Regular bike',
          color: REAL,
          w: 4,
          parts: [a],
          band: range('regular'),
          shade: 'rgba(255,255,255,.13)',
          dots: true,
          at: a[3],
          off: [-210, -30],
          offn: [-120, -34],
        },
      ],
    }),
    {
      text: S.narrow
        ? 'Extra time uphill, by metres climbed in a hundred'
        : 'Extra time uphill, by metres climbed in a hundred. The bands are the likely ranges',
      read: i =>
        `<b>${num(D.hill.regular[i][0], 1)} to ${num(D.hill.regular[i][1], 1)} m in a hundred</b><br>${say('Regular bike', D.hill.regular[i])}<br>${say('Electric bike', D.hill.electric[i])}`,
    },
  );
}

export function hundred(S, D) {
  const el = $('#hundred'),
    LIMIT = 1.5,
    RUN = 9000,
    R = D.hundred.map(r => ({ ...r, ...track(r.p) }));
  for (const r of R) {
    const a = Math.min(...r.x),
      b = Math.max(...r.x),
      c = Math.min(...r.y),
      d = Math.max(...r.y);
    r.c = [(a + b) / 2, (c + d) / 2];
    r.size = Math.max(b - a, d - c, 1);
  }
  const sorted = R.map((_, i) => i).sort((a, b) => R[b].w - R[a].w || R[b].s / R[b].need - R[a].s / R[a].need),
    rank = [];
  sorted.forEach((v, i) => {
    rank[v] = i;
  });
  let t0 = 0,
    run = 0,
    open = 0,
    state = '',
    hover = -1;
  const cells = () => {
    const q = S.room(el),
      top = S.narrow ? 26 : 40,
      n = 10,
      s = Math.min(q.w / n, (q.h - top) / n, 84),
      x = q.x + (S.narrow ? (q.w - s * n) / 2 : 0),
      y = q.y + top;
    return {
      s,
      at: i => [x + ((i % n) + 0.5) * s, y + (Math.floor(i / n) + 0.5) * s],
      find: (px, py) => {
        const c = Math.floor((px - x) / s),
          r = Math.floor((py - y) / s);
        return c < 0 || c >= n || r < 0 || r >= n ? -1 : r * n + c;
      },
    };
  };
  return {
    a: 0,
    dim: 0.13,
    enter() {
      if (state !== 'told') {
        t0 = performance.now();
        run = t0 + 2300;
        state = calm ? 'told' : 'wait';
      }
      S.fly(
        S.fit(
          S.stands.map(s => [s.x, s.y]),
          S.room(el),
          0.2,
          0,
        ),
        900,
      );
    },
    move(x, y) {
      const k = cells().find(x, y),
        i = k < 0 ? -1 : state === 'told' ? sorted[k] : k;
      hover = i;
      S.wake();
      if (i < 0) return tip();
      const r = R[i],
        m = v => Math.max(1, Math.round(v / 60));
      tip(
        `<b>${S.stands[r.o].name}</b> to <b>${S.stands[r.d].name}</b><br>${m(r.s)} minutes, the way needs ${m(r.need)}`,
        x,
        y,
      );
    },
    away() {
      hover = -1;
      tip();
      S.wake();
    },
    leave() {
      tip();
      hover = -1;
    },
    click(x, y) {
      this.move(x, y);
    },
    draw(g, now) {
      const c = cells(),
        T = calm ? 1e9 : now - t0 - 300,
        live = S.now === this;
      let busy = false,
        riding = 0;
      if (state === 'wait' && live) {
        busy = true;
        if (now >= run) state = 'run';
      }
      const tau = state === 'wait' ? 0 : state === 'run' ? clamp((now - run) / RUN, 0, 1) : 1;
      if (state === 'run') {
        busy = true;
        if (tau >= 1) {
          state = 'told';
          open = now;
        }
      }
      for (let i = 0; i < 100; i++) {
        const r = R[i],
          u = ease(clamp((T - (i % 14) * 38) / 1100, 0, 1)),
          v = state === 'told' ? ease(clamp((calm ? 1e9 : now - open - 700 - rank[i] * 5) / 900, 0, 1)) : 0;
        if (u < 1 || (state === 'told' && v < 1)) busy = true;
        const a = c.at(i),
          b = c.at(rank[i]),
          k = mix(S.cam.k, (c.s * 0.68) / r.size, u) * (i === hover ? 1.25 : 1),
          x = mix(S.X(r.c[0]), mix(a[0], b[0], v), u),
          y = mix(S.Y(r.c[1]), mix(a[1], b[1], v), u),
          n = r.x.length,
          e = tau * LIMIT * r.need,
          home = e >= r.s;
        if (!home) riding++;
        const px = j => x + (r.x[j] - r.c[0]) * k,
          py = j => y - (r.y[j] - r.c[1]) * k;
        g.beginPath();
        for (let j = 0; j < n; j++) g[j ? 'lineTo' : 'moveTo'](px(j), py(j));
        g.strokeStyle = `rgba(255,255,255,${state === 'wait' ? mix(0.3, 0.62, u) : home ? 0.3 : 0.2})`;
        g.lineWidth = S.narrow ? 1.2 : 1.6;
        if (i === hover) {
          g.strokeStyle = YOU;
          g.lineWidth = 2.6;
        }
        g.stroke();
        if (state !== 'wait' && !home) {
          // the way so far, and the rider at its end
          g.beginPath();
          g.moveTo(px(0), py(0));
          let j = 1;
          for (; j < n && r.t[j] <= e; j++) g.lineTo(px(j), py(j));
          const f = j < n ? (e - r.t[j - 1]) / (r.t[j] - r.t[j - 1] || 1) : 1,
            hx = j < n ? mix(px(j - 1), px(j), f) : px(n - 1),
            hy = j < n ? mix(py(j - 1), py(j), f) : py(n - 1);
          g.lineTo(hx, hy);
          g.strokeStyle = i === hover ? YOU : '#fff';
          g.lineWidth = S.narrow ? 1.6 : 2.2;
          g.stroke();
          S.dot(g, hx, hy, S.narrow ? 2.2 : 3.2, '#fff');
        }
      }
      S.caption(g, el, state === 'wait' ? 'A hundred rides in Tartu' : 'Still riding', state === 'wait' ? '' : riding);
      return busy && live;
    },
  };
}

export function night(S, D) {
  const el = $('#night'),
    K = S.stands[D.night.stand],
    A = 15 * 3600,
    B = 25 * 3600,
    scrub = $('#nscrub');
  const R = D.night.rides.map(([kind, t, p]) => {
    const q = track(p);
    return { kind, x: q.x, y: q.y, s: q.t, T: q.T, t: t * 2 };
  });
  const ends = R.filter(r => r.kind & 1)
      .map(r => r.t + r.T)
      .sort((a, b) => a - b),
    starts = R.filter(r => r.kind & 2)
      .map(r => r.t)
      .sort((a, b) => a - b),
    top = Math.max(...D.night.came, ...D.night.left);
  $('#hist').innerHTML = D.night.came
    .map((a, i) => {
      const b = D.night.left[i],
        h = v => (v / top) * 58;
      return `<rect x="${i * 10 + 1}" width="8" y="${60 - h(a)}" height="${h(a)}" fill="#fff"/><rect x="${i * 10 + 1}" width="8" y="${60 - h(a) - h(b)}" height="${h(b)}" fill="#7d8087"/>`;
    })
    .join('');
  let t = A,
    rest = 0;
  if (calm) t = 21 * 3600;
  const frame = () => {
    const q = S.room(el);
    if (S.narrow) {
      q.y += 112;
      q.h -= 112;
    }
    return S.fit(
      [
        [K.x, K.y + 350],
        [-2300, -1700],
        [2300, -1500],
        [K.x - 500, K.y],
      ],
      q,
      0.3,
      S.narrow ? 4 : 20,
    );
  }; // on a phone the clock sits above the map
  scrub.oninput = () => {
    t = A + (scrub.value / 1000) * (B - A);
    rest = -2500;
    S.wake();
  };
  return {
    a: 0,
    enter() {
      S.fly(frame());
    },
    look: now => S.fly(frame(), now === true ? 0 : 900),
    draw(g, now, dt) {
      const live = S.now === this;
      if (live && !S.flying && !calm) {
        if (rest < 0) rest = Math.min(0, rest + dt);
        else if (t < B) t = Math.min(B, t + (dt * (B - A)) / 24e3);
        else if ((rest += dt) > 2600) {
          rest = 0;
          t = A;
        }
      }
      const X = S.X(K.x),
        Y = S.Y(K.y),
        here = Math.max(0, ends.filter(e => e <= t).length - starts.filter(s => s <= t).length);
      for (const r of R) {
        const u = t - r.t;
        if (u < 0 || u > r.T + 900) continue;
        const a = Math.max(0, u - 900),
          n = r.x.length,
          fade = clamp(1 - (u - r.T) / 900, 0, 1);
        if (!(fade > 0)) continue;
        g.beginPath();
        let pen = false,
          hx,
          hy;
        for (let i = 0; i < n; i++) {
          if (r.s[i] < a) continue;
          if (r.s[i] > u) {
            if (i && r.s[i - 1] <= u) {
              const f = (u - r.s[i - 1]) / (r.s[i] - r.s[i - 1] || 1);
              hx = S.X(mix(r.x[i - 1], r.x[i], f));
              hy = S.Y(mix(r.y[i - 1], r.y[i], f));
              g[pen ? 'lineTo' : 'moveTo'](hx, hy);
            }
            break;
          }
          const px = S.X(r.x[i]),
            py = S.Y(r.y[i]);
          g[pen ? 'lineTo' : 'moveTo'](px, py);
          pen = true;
        }
        g.strokeStyle = `rgba(255,255,255,${0.5 * fade})`;
        g.lineWidth = 1.8;
        g.stroke();
        if (hx !== undefined) S.dot(g, hx, hy, 3.2, '#fff');
      }
      const rad = 7 + Math.sqrt(here) * (S.narrow ? 2.2 : 3.4);
      S.dot(g, X, Y, rad, 'rgba(255,255,255,.2)');
      S.dot(g, X, Y, 6, '#fff');
      const name = 'Metallica parkla',
        o = { size: S.narrow ? 15 : 17, bold: true },
        c = { color: '#c9c9c6', size: S.narrow ? 14 : 16 };
      g.font = `600 ${o.size}px "Schibsted Grotesk", sans-serif`;
      if (X + rad + 24 + g.measureText(name).width < S.W) {
        S.label(g, name, X + rad + 12, Y - 11, { ...o, align: 'left' });
        S.label(g, `${here} bikes here`, X + rad + 12, Y + 12, { ...c, align: 'left' });
      } else {
        S.label(g, name, X, Y - rad - 38, o);
        S.label(g, `${here} bikes here`, X, Y - rad - 16, c);
      }
      $('#ntime').textContent = hhmm(Math.floor(t / 300) * 300);
      const v = ((t - A) / (B - A)) * 1000;
      if (rest >= 0) scrub.value = v;
      scrub.style.setProperty('--p', v / 10 + '%');
      return live && !calm;
    },
  };
}

export function calmer(S, D) {
  const el = $('#calm'),
    G = S.streets,
    q = dec(D.use),
    U = [];
  for (let i = 0, k = 0; i < q.length; i += 3) U.push([(k += q[i]), q[i + 1], q[i + 2]]);
  const MAX = Math.max(...U.map(u => Math.max(u[1], u[2]))),
    LONG = 5200,
    SHORT = 3000,
    FADE = 900;
  let pics = null,
    t0 = 0,
    first = true,
    last = -1;
  const wipe = () => {
    const f = S.light;
    f.setTransform(1, 0, 0, 1, 0, 0);
    f.globalCompositeOperation = 'source-over';
    f.clearRect(0, 0, f.canvas.width, f.canvas.height);
    last = -1;
  };
  const paint = w => {
    // one still picture: every street as wide and bright as the number of rides on it
    const c = document.createElement('canvas'),
      b = S.back.canvas,
      d = S.dpr,
      { x, y, k } = S.cam,
      g = c.getContext('2d');
    c.width = b.width;
    c.height = b.height;
    g.setTransform(d * k, 0, 0, d * k, d * (S.W / 2 - x * k), d * (S.H / 2 + y * k));
    g.lineCap = g.lineJoin = 'round';
    for (const u of U.filter(u => u[w] > 2).sort((a, b) => a[w] - b[w])) {
      const [i] = u,
        f = Math.sqrt(u[w] / MAX),
        m = G.M[i],
        a = G.A[i],
        e = G.B[i],
        l = Math.round((w === 1 ? 255 : 196) * (0.16 + 0.84 * Math.min(1, f * 1.25)));
      g.beginPath();
      g.moveTo(G.x[a], -G.y[a]);
      for (let j = 0; j < m.length; j += 2) g.lineTo(m[j], -m[j + 1]);
      g.lineTo(G.x[e], -G.y[e]);
      g.strokeStyle = `rgb(${l},${l},${l})`;
      g.lineWidth = (0.7 + (S.narrow ? 4 : 6.5) * f) / k;
      g.stroke();
    }
    return c;
  };
  const frame = () =>
    S.fit(
      S.stands.filter((s, k) => !S.skip.has(k) && Math.hypot(s.x, s.y) < 2900).map(s => [s.x, s.y]),
      S.room(el),
      0.3,
      6,
    );
  return {
    a: 0,
    dim: 0.75,
    enter() {
      S.fly(frame());
      pics = null;
      t0 = 0;
      first = true;
    },
    look: now => {
      pics = null;
      wipe();
      S.fly(frame(), now === true ? 0 : 900);
    },
    leave() {
      S.light.canvas.style.opacity = 0;
    },
    draw(g, now) {
      const live = S.now === this;
      if (!live) return false;
      if (S.flying) return true;
      if (!pics) {
        pics = [paint(2), paint(1)];
        t0 = now;
        S.light.canvas.style.opacity = 1;
      }
      const T = SHORT + LONG,
        s = (now - t0) % T,
        f = calm
          ? 1
          : s < SHORT
            ? clamp(1 - s / FADE, 0, 1) * (first && now - t0 < SHORT ? 0 : 1)
            : clamp((s - SHORT) / FADE, 0, 1),
        e = ease(f);
      if (now - t0 > T) first = false;
      if (e !== last) {
        last = e;
        wipe();
        const f = S.light;
        f.globalAlpha = 1 - e;
        if (e < 1) f.drawImage(pics[0], 0, 0);
        f.globalAlpha = e;
        if (e > 0) f.drawImage(pics[1], 0, 0);
        f.globalAlpha = 1;
      }
      S.caption(g, el, 'If everyone took', 'the shortest way', 1 - e);
      S.caption(g, el, 'Where people', 'really rode', e);
      return live && !calm;
    },
  };
}

export function way(S, D) {
  const el = $('#way'),
    read = $('.read', el),
    box = $('.say', el),
    G = S.streets,
    rides = D.way.map(r => ({ ...r, real: Line.read(r.real), model: Line.read(r.model) }));
  let i = -1,
    r,
    A,
    B,
    goal,
    corners,
    parts,
    tree,
    ghost,
    state = '',
    t0 = 0,
    mine,
    pts,
    back,
    first = true;
  const look = now => S.fly(S.fit(pts, S.room(el), 0.3, S.narrow ? 40 : 54), now === true ? 0 : 1200),
    ends = () => {
      const h = Math.max(700, Math.hypot(A.x - B.x, A.y - B.y) * 0.36),
        x = (A.x + B.x) / 2,
        y = (A.y + B.y) / 2;
      return [
        [A.x, A.y],
        [B.x, B.y],
        [x - h, y - h],
        [x + h, y + h],
      ];
    };
  const take = k => {
    i = (k + rides.length) % rides.length;
    r = rides[i];
    A = S.stands[r.o];
    B = S.stands[r.d];
    pts = ends();
    ghost = mine = null;
    parts = [];
  };
  /* on its own: ride after ride, first the real way, then the guess */
  function auto(k) {
    take(k);
    state = 'auto';
    for (const l of [r.real, r.model]) for (const q of l.dots(200)) pts.push([q[0], q[1]]);
    t0 = performance.now() + 1100;
    look();
  }
  /* for those who want to try */
  const title = $('h2', el),
    found = title.textContent;
  $('#try').onclick = () => {
    title.textContent = 'Can you do better?';
    read.hidden = true;
    box.hidden = false;
    $('#over').style.cursor = 'crosshair';
    start(i + 1);
  };
  const stop = () => {
    title.textContent = found;
    box.hidden = true;
    read.hidden = false;
    $('#over').style.cursor = '';
    S.layout();
    auto(i + 1);
  };
  function start(k) {
    take(k);
    state = 'draw';
    const a = r.real.at(0),
      b = r.real.at(r.real.L);
    goal = G.near(b[0], b[1]);
    corners = [G.near(a[0], a[1])];
    tree = G.tree(corners[0]);
    say(
      box,
      `<p>At ${r.t} someone rode from <b>${A.name}</b> to <b>${B.name}</b>. ${S.narrow ? 'Tap along the streets you think they took' : 'Move over the map and click at the corners'}. Finish at the ring.</p>
      <div class="row"><button class="alt" data-do="stop">Back</button><button class="alt" data-do="undo" hidden>Undo</button></div>`,
      { undo, stop },
    );
    back = $('[data-do=undo]', box);
    S.layout();
    look();
  }
  const pick = (x, y) => {
    if (Math.hypot(x - S.X(B.x), y - S.Y(B.y)) < (S.narrow ? 34 : 28)) return goal;
    const [wx, wy] = S.world(x, y);
    return G.near(wx, wy);
  };
  function undo() {
    parts.pop();
    corners.pop();
    tree = G.tree(corners.at(-1));
    ghost = null;
    back.hidden = !parts.length;
    S.wake();
  }
  function finish() {
    state = 'done';
    t0 = performance.now() + 250;
    ghost = null;
    const l = new Line(parts.flat());
    mine = { line: l, score: overlap(r.real, l) };
    for (const l of [r.real, r.model, mine.line]) for (const q of l.dots(200)) pts.push([q[0], q[1]]);
    look();
    setTimeout(
      () => {
        if (state !== 'done') return;
        const you = Math.round(mine.score),
          it = r.so[1],
          head =
            you >= 90
              ? 'Almost exactly their way.'
              : you > it + 3
                ? 'You beat the machine.'
                : you >= it - 3
                  ? 'As good as the machine.'
                  : 'The machine was closer.';
        say(
          box,
          `<p class="big">${head}</p>${duel([
            ['You', you + '%', '', YOU],
            ['Machine', it + '%', '', MACHINE],
          ])}<div class="row"><button class="go" data-do="more">Another ride</button><button class="alt" data-do="stop">Back</button></div>`,
          { more: () => start(i + 1), stop },
        );
        S.layout();
      },
      calm ? 0 : 1500,
    );
  }
  const stroke = (g, l, w, c, p = 1, a = 1) => {
    if (p <= 0) return;
    g.save();
    g.globalAlpha *= a;
    g.beginPath();
    l.trace(g, S, 0, l.L * p);
    g.strokeStyle = c;
    g.lineWidth = w;
    g.stroke();
    g.restore();
  };
  return {
    a: 0,
    enter() {
      if (state === 'draw' || state === 'done') look();
      else auto(i + 1);
    },
    look,
    resize: () => i >= 0 && look(true),
    get cursor() {
      return state === 'draw' ? 'crosshair' : 'default';
    },
    move(x, y) {
      if (state !== 'draw') return;
      ghost = G.way(tree, pick(x, y));
      S.wake();
    },
    away() {
      ghost = null;
      S.wake();
    },
    click(x, y) {
      if (state !== 'draw' || S.flying) return;
      const n = pick(x, y);
      if (n === corners.at(-1)) return;
      parts.push(G.way(tree, n));
      if (n === goal) return finish();
      corners.push(n);
      tree = G.tree(n);
      ghost = null;
      back.hidden = false;
      S.wake();
    },
    draw(g, now) {
      if (i < 0) return false;
      const live = S.now === this;
      let busy = false;
      const ax = S.X(A.x),
        ay = S.Y(A.y),
        bx = S.X(B.x),
        by = S.Y(B.y),
        t = calm ? 1e9 : now - t0;
      if (state === 'draw') {
        if (parts.length) stroke(g, new Line(parts.flat()), 6, YOU);
        if (ghost?.length > 2) stroke(g, new Line(ghost), 6, YOU, 1, 0.45);
        for (const n of corners.slice(1)) {
          S.dot(g, S.X(G.x[n]), S.Y(G.y[n]), 5, '#000');
          S.dot(g, S.X(G.x[n]), S.Y(G.y[n]), 3.4, YOU);
        }
        S.ring(g, bx, by, 11 + (calm ? 0 : 5 * (1 + Math.sin(now / 420))), 'rgba(255,255,255,.35)', 2);
        busy = !calm;
      } else {
        const p = clamp(t / 1500, 0, 1),
          q = clamp((t - 1300) / 1200, 0, 1);
        if (mine) stroke(g, mine.line, 13, YOU, 1, 0.85);
        stroke(g, r.model, 8, '#000', ease(q));
        stroke(g, r.model, 6.5, MACHINE, ease(q));
        stroke(g, r.real, 4.2, '#000', ease(p));
        stroke(g, r.real, 2.6, REAL, ease(p));
        if (p < 1 && p > 0) {
          const h = r.real.at(ease(p) * r.real.L);
          S.dot(g, S.X(h[0]), S.Y(h[1]), 6, REAL);
        }
        busy = q < 1;
        if (state === 'auto') {
          S.caption(g, el, 'This ride', q < 1 ? '' : `${r.so[1]}% found`);
          if (!calm && live) {
            busy = true;
            if (t > 6400) auto(i + 1);
          }
        }
      }
      S.dot(g, ax, ay, 8, '#fff');
      S.dot(g, bx, by, 9, '#000');
      S.ring(g, bx, by, 9, '#fff', 3);
      const avoid = [];
      for (const l of state === 'draw' ? [parts.length ? new Line(parts.flat()) : null] : [r.real, r.model, mine?.line])
        if (l) for (const q of l.dots(60)) avoid.push([S.X(q[0]), S.Y(q[1])]);
      const c = S.room(el);
      avoid.push([ax, ay, 9], [bx, by, 12], ...[0, 60, 120, 180].map(d => [c.x + d, c.y + 6, 20, 9]));
      S.tag(g, A.name, ax, ay, 9, { bold: true, avoid });
      S.tag(g, B.name, bx, by, 13, { bold: true, avoid });
      return busy && (live || state !== 'auto');
    },
  };
}

export function end(S, D) {
  const el = $('#end'),
    T = S.stands,
    rides = D.end.map(r => {
      const real = Line.read(r.real),
        k = r.belief.findLastIndex(b => b[0][0] !== r.d) + 1;
      return { ...r, real, known: k };
    }),
    TIME = 9000,
    HOLD = 3400,
    rad = new Float32Array(T.length),
    H = D.heading;
  const cx = p => 10 + p * 4.2,
    cy = v => 118 - v * 1.3,
    curve = $('#curve');
  curve.innerHTML =
    `<path d="M${cx(0)} ${cy(0)}H${cx(100)}" stroke="#54565c" fill="none"/><path d="${H.map((v, i) => `${i ? 'L' : 'M'}${cx(i * 10)} ${cy(v)}`).join('')}" stroke="${MACHINE}" stroke-width="3.5" fill="none" stroke-linejoin="round" stroke-linecap="round"/>` +
    [
      [0, H[0]],
      [50, H[5]],
      [80, H[8]],
    ]
      .map(
        ([p, v], i) =>
          `<circle cx="${cx(p)}" cy="${cy(v)}" r="5" fill="#000" stroke="${MACHINE}" stroke-width="3"/><text x="${cx(p) + (i ? -12 : 0)}" y="${cy(v) - (i ? 10 : 16)}" fill="#fff" font-family="Finlandica" font-weight="500" font-size="25" text-anchor="${i ? 'end' : 'start'}">${num(v)}</text>`,
      )
      .join('') +
    [
      [0, 'start', 'start'],
      [50, 'middle', 'halfway'],
      [100, 'end', 'arrival'],
    ]
      .map(
        ([p, a, t]) =>
          `<text x="${p === 0 ? 6 : cx(p)}" y="146" fill="#93959b" font-size="16" text-anchor="${a}">${t}</text>`,
      )
      .join('') +
    '<circle id="at" r="7" fill="#fff"/>';
  const at = $('#at');
  let i = -1,
    r,
    p = 0,
    hold = 0;
  const frame = () =>
    S.fit(
      T.filter(
        (s, k) => !S.skip.has(k) && (Math.hypot(s.x, s.y) < 3000 || rides.some(q => q.d === k || q.o === k)),
      ).map(s => [s.x, s.y]),
      S.room(el),
      0.3,
      12,
    );
  const start = k => {
    i = k % rides.length;
    r = rides[i];
    p = calm ? 0.5 : 0;
    hold = 0;
  };
  return {
    a: 0,
    dim: 0.8,
    enter() {
      S.fly(frame());
      if (i < 0) start(0);
    },
    look: now => S.fly(frame(), now === true ? 0 : 900),
    draw(g, now, dt) {
      if (i < 0) return false;
      const live = S.now === this;
      if (live && !S.flying && !calm) {
        if (p < 1) p = Math.min(1, p + dt / TIME);
        else if ((hold += dt) > HOLD) start(i + 1);
      }
      const belief = r.belief[Math.min(9, Math.floor(p * 10 + 1e-6))],
        goal = new Float32Array(T.length),
        done = p >= 1;
      if (hold === 0) for (const [k, q] of belief) goal[k] = 5 + Math.sqrt(q) * (S.narrow ? 3 : 4.6);
      T.forEach((s, k) => {
        if (!S.skip.has(k)) S.dot(g, S.X(s.x), S.Y(s.y), S.narrow ? 2.6 : 3.4, '#8a8d93');
      });
      for (let k = 0; k < rad.length; k++) {
        rad[k] = calm ? goal[k] : rad[k] + (goal[k] - rad[k]) * (1 - Math.exp(-dt / 170));
        if (rad[k] > 0.5) {
          g.save();
          g.globalAlpha *= 0.46;
          S.dot(g, S.X(T[k].x), S.Y(T[k].y), rad[k], MACHINE);
          g.restore();
        }
      }
      g.beginPath();
      r.real.trace(g, S, 0, r.real.L * p);
      g.strokeStyle = REAL;
      g.lineWidth = 3;
      g.stroke();
      const o = T[r.o],
        e = T[r.d],
        h = r.real.at(r.real.L * p);
      S.dot(g, S.X(o.x), S.Y(o.y), 5, '#fff');
      if (done) {
        S.dot(g, S.X(e.x), S.Y(e.y), 6, '#fff');
        S.ring(g, S.X(e.x), S.Y(e.y), 14, '#fff', 3);
        S.tag(g, e.name, S.X(e.x), S.Y(e.y), 15, {
          bold: true,
          avoid: r.real.dots(70).map(q => [S.X(q[0]), S.Y(q[1])]),
        });
      } else {
        S.dot(g, S.X(h[0]), S.Y(h[1]), 13, 'rgba(255,255,255,.2)');
        S.dot(g, S.X(h[0]), S.Y(h[1]), 6, '#fff');
      }
      const [k, q] = belief[0];
      if (!done) S.caption(g, el, 'Best guess', `${T[k].name}, ${Math.round(q)}%`);
      else if (r.known === 0) S.caption(g, el, 'Known', 'from the start');
      else if (r.known > 9) S.caption(g, el, 'Not known', 'until it arrived');
      else S.caption(g, el, 'Known after', `${r.known * 10}% of the way`);
      const u = Math.min(p * 10, 9),
        a = Math.floor(u),
        v = mix(H[a], H[Math.min(9, a + 1)], u - a);
      at.setAttribute('cx', cx(u * 10));
      at.setAttribute('cy', cy(v));
      return live && !calm;
    },
  };
}
