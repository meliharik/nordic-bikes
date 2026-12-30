import { $, YOU, REAL, WEEK, calm, clamp, mix, ease, num, hhmm, tip } from '../lib.js';
import { pair } from './common.js';

const FONT = '"Schibsted Grotesk", sans-serif',
  LESS = '#5aa9ff', // the other side of amber: fewer bikes than in the morning
  signed = (v, d = 0) => `${v < 0 ? '−' : '+'}${num(Math.abs(v), d)}`,
  hh = h => `${h % 24}:00`;

/** Screens of words and numbers. Nothing is drawn behind them. */
const sheet = () => ({ a: 0, dim: 0, sheet: true, draw: () => false });
export const brief = sheet;
export const numbers = sheet;
export const method = sheet;

/** Where to go from here. The photo before it is cut into pieces, and every piece becomes the photo of a city. */
export function next() {
  const el = $('#next'),
    list = [...el.querySelectorAll('.card img')];
  return {
    ...sheet(),
    columns: () => {
      const top = el.getBoundingClientRect();
      return list.map(img => {
        const r = img.getBoundingClientRect();
        return { x: r.left - top.left, y: r.top - top.top, w: r.width, h: r.height, color: '#17181b', img };
      });
    },
  };
}

/** Every year as it was counted, and with the weather that is usual for its weeks. */
export const normal = pair('normal', (D, S) => {
  const Q = D.normal.filter(q => q[0] >= (D.normalfrom ?? 0)),
    of = k => Q.map(q => [q[0], q[k] / 1000]);
  return {
    x: [Q[0][0] - 0.15, Q.at(-1)[0] + 0.2],
    // what the weather did stands under the years, on a phone there is no room for it
    xt: n =>
      Q.map(q => [
        q[0],
        n
          ? `’${String(q[0]).slice(2)}`
          : `${q[0]}\n${Math.abs(q[3]) < 0.05 ? '0' : signed(q[3], Math.abs(q[3]) < 0.95 ? 1 : 0)}%`,
      ]),
    text: S.narrow ? 'Thousand rides in each year' : 'Thousand rides in each year, and what its weather added or took',
    fill: false,
    dots: true,
    legend: true,
    lines: [
      { name: 'With the usual weather', p: of(2) },
      { name: 'As counted', p: of(1) },
    ],
    read: (p, q) => {
      const y = Q.find(v => v[0] === q[0]);
      return `<b>${y[0]}</b><br>${num(y[1])} rides<br>${num(Math.round(y[2] / 1000) * 1000)} with the usual weather<br>weather ${signed(y[3], 1)}%, likely ${signed(y[4], 1)} to ${signed(y[5], 1)}`;
    },
  };
});

/** An average week, hour by hour. A row begins at five in the morning, so that a Friday night stays with its Friday. */
export function week(S, D) {
  const el = $('#week'),
    W = D.hourweek,
    DAWN = 5,
    top = Math.max(...W),
    cell = (d, c) => {
      const h = (DAWN + c) % 24,
        day = (d + (h < DAWN ? 1 : 0)) % 7;
      return { d, c, h, day, v: W[day * 24 + h] };
    },
    Q = WEEK.flatMap((_, d) => [...Array(24)].map((_, c) => cell(d, c))),
    best = Q.find(q => q.v === top),
    all = WEEK.map((_, d) => Q.filter(q => q.d === d).reduce((a, q) => a + q.v, 0)),
    shade = v => {
      const k = Math.pow(v / top, 0.85);
      return `rgb(${[18, 19, 22].map(c => Math.round(mix(c, 255, k))).join(',')})`;
    };
  let hot = null,
    t0 = 0,
    seen = false;
  const box = () => {
    const q = S.room(el),
      n = S.narrow,
      l = n ? 38 : 104 * S.f,
      r = n ? 0 : 74 * S.f,
      w = (q.w - l - r) / 24,
      h = Math.min((q.h - (n ? 74 : 150)) / 7, w * (n ? 2.6 : 1.75)),
      y = q.y + (q.h - h * 7) / 2 + (n ? 18 : 22);
    return { x: q.x + l, y, w, h, l, r, n };
  };
  return {
    a: 0,
    dim: 0.13,
    enter() {
      if (!seen) t0 = performance.now() + 250;
      seen = true;
      S.wake();
    },
    move(x, y) {
      const b = box(),
        c = Math.floor((x - b.x) / b.w),
        d = Math.floor((y - b.y) / b.h);
      hot = c >= 0 && c < 24 && d >= 0 && d < 7 ? Q[d * 24 + c] : null;
      tip(
        hot
          ? `<b>${WEEK[hot.day]}, ${hh(hot.h)} to ${hh(hot.h + 1)}</b><br>${num(hot.v, top < 100 ? 1 : 0)} rides`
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
        u = calm ? 1 : clamp((now - t0) / 1300, 0, 1),
        gap = b.n ? 1 : 2.5,
        font = (size, weight = 400) => (g.font = `${weight} ${size}px ${FONT}`),
        small = b.n ? 12.5 : 14.5 * S.f;
      S.caption(g, el, 'Rides in each hour of an average week', '', 1, b.y - (b.n ? 44 : 76 * S.f));
      g.textBaseline = 'middle';
      font(small);
      g.textAlign = 'center';
      g.fillStyle = '#93959b';
      for (const h of b.n ? [6, 12, 18, 24] : [6, 9, 12, 15, 18, 21, 24, 27])
        g.fillText(h === 24 ? (b.n ? '24:00' : 'midnight') : hh(h), b.x + (h - DAWN) * b.w, b.y - (b.n ? 10 : 13));
      if (!b.n) {
        // the hours that count as commuting in the text
        for (const h of [6, 15]) {
          const x = b.x + (h - DAWN) * b.w + 2,
            y = b.y - 30 * S.f;
          g.fillStyle = '#fff';
          g.fillRect(x, y, b.w * 3 - 4, 2);
          g.fillText('rush hour', x + b.w * 1.5, y - 12 * S.f);
        }
      }
      WEEK.forEach((name, d) => {
        const y = b.y + (d + 0.5) * b.h;
        g.textAlign = 'left';
        g.fillStyle = hot?.d === d ? '#fff' : '#c9c9c6';
        font(b.n ? 13 : 15.5 * S.f);
        g.fillText(b.n ? name.slice(0, 3) : name, b.x - b.l, y);
        if (!b.n) {
          g.textAlign = 'right';
          g.fillStyle = '#93959b';
          g.fillText(num(all[d]), b.x + b.w * 24 + b.r - 4, y);
        }
      });
      if (!b.n) {
        g.textAlign = 'right';
        font(small);
        g.fillText('a day', b.x + b.w * 24 + b.r - 4, b.y - 13);
      }
      for (const q of Q) {
        const a = clamp(u * 2.2 - (q.c / 24) * 1.2, 0, 1);
        if (a <= 0) continue;
        g.save();
        g.globalAlpha *= a;
        g.beginPath();
        g.roundRect(b.x + q.c * b.w + gap / 2, b.y + q.d * b.h + gap / 2, b.w - gap, b.h - gap, b.n ? 1.5 : 3);
        g.fillStyle = q === hot ? YOU : shade(q.v);
        g.fill();
        g.restore();
      }
      if (u >= 1) {
        g.beginPath();
        g.roundRect(b.x + best.c * b.w - 0.5, b.y + best.d * b.h - 0.5, b.w + 1, b.h + 1, b.n ? 2.5 : 4.5);
        g.strokeStyle = YOU;
        g.lineWidth = 2.5;
        g.stroke();
      }
      // what the grey means
      const w = b.n ? 92 : 150 * S.f,
        y = b.y + b.h * 7 + (b.n ? 9 : 24),
        x = b.x + b.w * 24 - w - (b.n ? 0 : 26 * S.f);
      for (let i = 0; i < 40; i++) {
        g.fillStyle = shade((i / 39) * top);
        g.fillRect(x + (i / 40) * w, y, w / 40 + 0.5, b.n ? 5 : 8);
      }
      font(small);
      g.fillStyle = '#93959b';
      g.textAlign = 'right';
      g.fillText(b.n ? `0 to ${num(top)} rides` : '0', x - 8, y + (b.n ? 3 : 4));
      g.textAlign = 'left';
      if (!b.n) g.fillText(`${num(top)} rides`, x + w + 8, y + 4);
      return u < 1;
    },
  };
}

/** Bikes that a stand has more or fewer than at five in the morning, on an average workday. */
export function tide(S, D) {
  const el = $('#tide'),
    T = S.stands,
    Q = D.tide
      .map(([k, ...v]) => ({ s: T[k], v: [0, ...v.map(q => q / 100)] }))
      .sort((a, b) => Math.max(...b.v.map(Math.abs)) - Math.max(...a.v.map(Math.abs))),
    END = Q[0].v.length - 1,
    top = D.tidetop + 1,
    most = Math.max(...Q[0].v.map(Math.abs)),
    HOUR = 760,
    parts = [
      [0, top, top * HOUR],
      [top, top, 2600],
      [top, END, (END - top) * HOUR],
      [END, END, 1500],
    ],
    long = parts.reduce((a, p) => a + p[2], 0),
    rank = [...Q].sort((a, b) => b.v[top] - a.v[top]),
    named = [...rank.slice(0, 3), ...rank.slice(-3)],
    big = clamp(34 * Math.sqrt(70 / Q.length), 19, 34);
  let t0 = 0,
    at = 0;
  const value = (q, h) => mix(q.v[Math.floor(h)], q.v[Math.min(END, Math.floor(h) + 1)], h % 1),
    R = v => Math.sqrt(Math.abs(v) / most) * big * (S.narrow ? 0.62 : S.f),
    frame = () => S.fit(S.inner, S.room(el), 0.3, S.narrow ? 16 : 36);
  return {
    a: 0,
    dim: 0.7,
    enter() {
      t0 = performance.now() + 900;
      S.fly(frame());
    },
    look: now => S.fly(frame(), now === true ? 0 : 900),
    move(x, y) {
      let best = null,
        d = 40;
      for (const q of Q) {
        const e = Math.max(0, Math.hypot(S.X(q.s.x) - x, S.Y(q.s.y) - y) - R(value(q, at)) * 0.6);
        if (e < d) {
          d = e;
          best = q;
        }
      }
      if (!best) return tip();
      const v = Math.round(best.v[top]);
      tip(
        `<b>${best.s.name}</b><br>${v ? `${num(Math.abs(v))} ${v > 0 ? 'more' : 'fewer'} ${Math.abs(v) === 1 ? 'bike' : 'bikes'}` : 'as many bikes'} at ${hh(top + 5)} than at 5:00`,
        x,
        y,
      );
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
      let t = calm ? parts[0][2] : Math.max(0, now - t0) % long;
      for (const [a, b, ms] of parts) {
        if (t <= ms) {
          at = mix(a, b, ms ? t / ms : 1);
          break;
        }
        t -= ms;
      }
      T.forEach((s, k) => {
        if (!S.skip.has(k) && s.n > 0) S.dot(g, S.X(s.x), S.Y(s.y), S.narrow ? 1.4 : 2, '#5f6269');
      });
      for (const q of Q) {
        const v = value(q, at),
          r = R(v),
          c = v > 0 ? '255,178,36' : '90,169,255';
        if (r < 1.2) continue;
        S.dot(g, S.X(q.s.x), S.Y(q.s.y), r, `rgba(${c},.34)`);
        S.ring(g, S.X(q.s.x), S.Y(q.s.y), r, `rgba(${c},.95)`, 1.6);
      }
      const avoid = Q.slice(0, 30).map(q => [S.X(q.s.x), S.Y(q.s.y), R(q.v[top]), 0.4]);
      for (const q of S.narrow ? [named[0], named.at(-1)] : named)
        S.tag(g, q.s.name, S.X(q.s.x), S.Y(q.s.y), R(q.v[top]), { bold: true, avoid, size: S.narrow ? 13 : 15 * S.f });
      S.caption(
        g,
        el,
        S.narrow ? 'Workday,' : 'An average workday,',
        hhmm((at + 5) * 3600 - (((at + 5) * 3600) % 900)),
      );
      S.scale(g, el);
      return S.now === this && !calm;
    },
  };
}
tide.colors = [YOU, LESS];

/** Words in several lines, none wider than allowed. */
function lines(g, text, w) {
  const out = [''];
  for (const word of text.split(' ')) {
    const q = `${out.at(-1)} ${word}`.trim();
    if (out.at(-1) && g.measureText(q).width > w) out.push(word);
    else out[out.length - 1] = q;
  }
  return out;
}

/** One line for each row: the best guess as a dot, the likely range as a line. Rows are [name, value, low, high, more]. */
export const ranges = (id, make) => (S, D) => {
  const el = $('#' + id),
    o = make(D, S),
    Q = o.rows,
    [a, b] = o.x,
    say = (v, d = o.digits || 0) => (+v.toFixed(d) ? signed(v, d) : num(0, d)) + (o.unit ?? '%');
  let hot = -1,
    t0 = 0,
    seen = false;
  const box = () => {
    const q = S.room(el),
      n = S.narrow,
      l = n ? 122 : 232 * S.f,
      r = n ? 44 : 78 * S.f,
      h = Math.min((q.h - (n ? 60 : 110)) / Q.length, n ? 54 : 62 * S.f),
      y = q.y + (q.h - h * Q.length) / 2 + (n ? 12 : 14);
    return { x: q.x + l, y, w: Math.min(q.w - l - r, 900), h, l, r, n };
  };
  return {
    a: 0,
    dim: 0.13,
    enter() {
      if (!seen) t0 = performance.now() + 300;
      seen = true;
      S.wake();
    },
    move(x, y) {
      const c = box(),
        i = Math.floor((y - c.y) / c.h);
      hot = i >= 0 && i < Q.length && x > c.x - c.l && x < c.x + c.w + c.r ? i : -1;
      tip(hot < 0 ? '' : o.read(Q[hot], say), x, y);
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
        u = calm ? 1 : clamp((now - t0) / 1500, 0, 1),
        X = v => c.x + ((clamp(v, a, b) - a) / (b - a)) * c.w,
        low = c.y + c.h * Q.length;
      S.caption(g, el, c.n ? o.short : o.text, '', 1, c.y - (c.n ? 14 : 30));
      g.textBaseline = 'middle';
      g.font = `400 ${c.n ? 12.5 : 14.5 * S.f}px ${FONT}`;
      const step = c.n ? o.step * 2 : o.step;
      for (let v = Math.ceil(a / step) * step; v <= b + 1e-9; v += step) {
        g.beginPath();
        g.moveTo(Math.round(X(v)) + 0.5, c.y);
        g.lineTo(Math.round(X(v)) + 0.5, low);
        g.strokeStyle = v ? '#1f2125' : '#7d8087';
        g.lineWidth = 1;
        g.stroke();
        g.fillStyle = '#93959b';
        g.textAlign = 'center';
        g.fillText(v ? say(v, 0) : o.zero || 'same', X(v), low + (c.n ? 13 : 20));
      }
      Q.forEach(([name, v, lo, hi, more], i) => {
        const e = ease(clamp(u * 1.9 - (i / Q.length) * 0.9, 0, 1)),
          y = c.y + (i + 0.5) * c.h,
          col = i === hot ? YOU : o.color?.(Q[i]) || REAL;
        g.font = `400 ${c.n ? 13 : 16 * S.f}px ${FONT}`;
        g.textAlign = 'left';
        g.fillStyle = i === hot ? '#fff' : '#dcdcd9';
        const t = lines(g, name, c.l - (c.n ? 8 : 24));
        if (name !== Q[i - 1]?.[0] || !more)
          t.forEach((q, k) => g.fillText(q, c.x - c.l, y + (k - (t.length - 1) / 2) * (c.n ? 14 : 19 * S.f)));
        if (more) {
          g.textAlign = 'right';
          g.fillStyle = '#93959b';
          g.font = `400 ${c.n ? 12 : 14.5 * S.f}px ${FONT}`;
          g.fillText(more, c.x - (c.n ? 8 : 24), y);
        }
        if (e <= 0) return;
        g.beginPath();
        g.moveTo(X(mix(v, lo, e)), y);
        g.lineTo(X(mix(v, hi, e)), y);
        g.strokeStyle = i === hot ? YOU : '#6d7078';
        g.lineWidth = c.n ? 3 : 4;
        g.stroke();
        S.dot(g, X(mix(0, v, e)), y, c.n ? 6.5 : 8.5, '#000');
        S.dot(g, X(mix(0, v, e)), y, c.n ? 4.8 : 6.5, col);
        if (e >= 1 && !c.n) {
          g.font = `600 ${16 * S.f}px ${FONT}`;
          g.fillStyle = '#fff';
          g.textAlign = 'right';
          g.fillText(say(v), c.x + c.w + c.r, y);
        }
      });
      return u < 1;
    },
  };
};

/** What stands around a busy stand. */
export const drivers = ranges('drivers', D => {
  const a = Math.floor(Math.min(0, ...D.drivers.map(q => q[2])) / 10) * 10,
    b = Math.ceil(Math.max(0, ...D.drivers.map(q => q[3])) / 10) * 10;
  return {
    rows: D.drivers,
    x: [a, b],
    step: b - a > 90 ? 40 : 20,
    text: 'Rides at a stand that has clearly more of this than others',
    short: 'Rides at a stand with more of this',
    read: ([name, v, lo, hi], say) => `<b>${name}</b><br>${say(v)} rides<br>likely ${signed(lo)} to ${say(hi)}`,
  };
});

/** A small column chart in the text. */
const spark = (title, v, from, to) => {
  const top = Math.max(...v.map(q => q || 0)),
    w = 400 / v.length;
  return `<div class="spark"><h3>${title}</h3><svg viewBox="0 0 400 56" preserveAspectRatio="none" aria-hidden="true">${v
    .map((q, i) =>
      q === null
        ? ''
        : `<rect x="${(i + 0.1) * w}" width="${0.8 * w}" y="${56 - Math.max(1, (q / top) * 56)}" height="${Math.max(1, (q / top) * 56)}"/>`,
    )
    .join('')}</svg><p><span>${from}</span><span>${to}</span></p></div>`;
};

/** Any stand, one at a time: its numbers in the text, its rides on the map. */
export function find(S, D) {
  const el = $('#find'),
    T = S.stands,
    list = $('#stand'),
    box = $('#found'),
    Y = D.findyears,
    Q = new Map(D.find.map(([k, rate, hours, to, minutes, alone], i) => [k, { i, rate, hours, to, minutes, alone }]));
  let on = D.order[D.findfirst ?? 0],
    hot = -1,
    t0 = 0;
  list.innerHTML = [...D.order]
    .sort((a, b) => T[a].name.localeCompare(T[b].name))
    .map(k => `<option value="${k}">${T[k].name}</option>`)
    .join('');
  const frame = () => S.fit(S.inner, S.room(el), 0.3, S.narrow ? 14 : 30);
  const show = k => {
    const q = Q.get(k),
      s = T[k],
      peak = q.hours.indexOf(Math.max(...q.hours));
    on = k;
    list.value = k;
    box.innerHTML = `<dl class="rows">
      <div><dt>Rides a day<small>number ${q.i + 1} of ${D.order.length}</small></dt><dd>${num(s.n, s.n < 3 ? 1 : 0)}</dd></div>
      <div><dt>Busiest hour</dt><dd>${hh(peak)}</dd></div>
      <div><dt>Half of the rides are shorter than</dt><dd>${num(q.minutes)} min</dd></div>
      <div><dt>Goes most often to<small>${T[q.to[0][0]].name}</small></dt><dd>${num(q.to[0][1])}%</dd></div>
      </dl>${
        Y.length > 1
          ? spark('Rides a day in each year', q.rate, Y[0], Y.at(-1))
          : spark('Rides in each hour', [...q.hours.slice(5), ...q.hours.slice(0, 5)], '5:00', '4:00')
      }`;
    t0 = performance.now();
    S.wake();
  };
  const near = (x, y) => {
    let best = -1,
      d = S.narrow ? 34 : 26;
    for (const k of D.order) {
      const e = Math.hypot(S.X(T[k].x) - x, S.Y(T[k].y) - y);
      if (e < d) {
        d = e;
        best = k;
      }
    }
    return best;
  };
  list.onchange = () => show(+list.value);
  show(on);
  const o = {
    a: 0,
    dim: 0.8,
    cursor: 'pointer',
    enter() {
      S.fly(frame());
      t0 = performance.now() + 700;
    },
    look: now => S.fly(frame(), now === true ? 0 : 900),
    move(x, y) {
      hot = near(x, y);
      const to = Q.get(on).to.find(q => q[0] === hot);
      tip(
        hot < 0
          ? ''
          : `<b>${T[hot].name}</b><br>${to ? `${num(to[1])}% of the rides from ${T[on].name} end here` : hot === on ? 'the chosen stand' : 'click to choose it'}`,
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
      const k = near(x, y);
      if (k >= 0 && k !== on) {
        tip();
        show(k);
      }
    },
    draw(g, now) {
      const q = Q.get(on),
        s = T[on],
        x = S.X(s.x),
        y = S.Y(s.y),
        u = calm ? 1 : clamp((now - t0) / 1100, 0, 1),
        R = p => 4 + Math.sqrt(p) * (S.narrow ? 3.4 : 5.4 * S.f),
        avoid = [[x, y, 10, 6]];
      for (const k of D.order) {
        const p = T[k];
        S.dot(g, S.X(p.x), S.Y(p.y), S.narrow ? 2.4 : 3.4, k === hot ? '#fff' : '#7d8087');
      }
      q.to.forEach(([k, p]) => avoid.push([S.X(T[k].x), S.Y(T[k].y), R(p) * 0.8, 1.6]));
      q.to.toReversed().forEach(([k, p], j) => {
        const e = ease(clamp(u * 1.6 - ((4 - j) / 5) * 0.6, 0, 1)),
          X = S.X(T[k].x),
          Y = S.Y(T[k].y),
          a = Math.atan2(Y - y, X - x) - 0.42,
          L = Math.hypot(X - x, Y - y) * 0.55;
        if (e <= 0) return;
        const cx = x + Math.cos(a) * L,
          cy = y + Math.sin(a) * L;
        g.beginPath();
        g.moveTo(x, y);
        for (let i = 1; i <= 24; i++) {
          const t = (i / 24) * e,
            r = 1 - t;
          g.lineTo(r * r * x + 2 * r * t * cx + t * t * X, r * r * y + 2 * r * t * cy + t * t * Y);
        }
        g.strokeStyle = 'rgba(255,255,255,.72)';
        g.lineWidth = 1 + p * (S.narrow ? 0.2 : 0.3);
        g.stroke();
        if (e < 1) return;
        S.dot(g, X, Y, R(p), 'rgba(255,255,255,.22)');
        S.ring(g, X, Y, R(p), '#fff', 2);
      });
      S.dot(g, x, y, 11, '#000');
      S.dot(g, x, y, 8, YOU);
      S.tag(g, s.name, x, y, 11, { bold: true, avoid, size: S.narrow ? 14 : 17 * S.f });
      if (u >= 1)
        for (const [k, p] of q.to.slice(0, S.narrow ? 2 : 4))
          S.tag(g, `${T[k].name}, ${num(p)}%`, S.X(T[k].x), S.Y(T[k].y), R(p), {
            avoid,
            size: S.narrow ? 12.5 : 15 * S.f,
          });
      S.scale(g, el);
      return u < 1;
    },
  };
  return o;
}
