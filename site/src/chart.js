import { calm, clamp, mix, num } from './lib.js';
const FONT = '"Schibsted Grotesk", sans-serif';

/** An axis from zero that ends just above the highest value, with round numbers on it. */
export function nice(top) {
  const e = Math.pow(10, Math.floor(Math.log10(top))),
    step = [0.1, 0.2, 0.5, 1, 2, 5].map(k => k * e).find(k => top / k <= 6) || e,
    t = [];
  for (let v = 0; v <= top * 1.001; v += step) t.push([+v.toFixed(6), num(v, step < 1 ? 1 : 0)]);
  const last = t.at(-1)[0];
  if (top - last > step * 0.55) t.push([last + step, num(last + step, step < 1 ? 1 : 0)]);
  return [Math.max(top * 1.07, t.at(-1)[0]), t];
}

/** A chart on the stage. Lines draw themselves from left to right, columns grow, and the pointer reads the values.
 *  o: x and y ranges, xt and yt ticks as [value, text], lines with parts of [x, y] points, cols as [x, y, colour, from],
 *  notes as [x, y, text, below], marks as [x, text, up] for an upright line, xs the places the pointer can stop at.
 *  What is likely is a range: [x, low, high] for columns, a band around a line. */
export class Chart {
  constructor(S, el, o) {
    this.S = S;
    this.el = el;
    this.o = o;
    this.i = -1;
  }
  get box() {
    const S = this.S,
      q = S.room(this.el),
      n = S.narrow,
      h = Math.min(q.h, n ? 420 : 600),
      top = n ? 44 : 70;
    const l = this.o.points ? (n ? 74 : 92) : n ? 38 : 56,
      low = this.o.top ? (n ? 34 : 44) : 0;
    return {
      x: q.x + l,
      y: q.y + (q.h - h) / 2 + top + low,
      w: q.w - l - (n ? 6 : 16),
      h: h - top - low - (n ? 26 : 34),
      n,
    };
  }
  move(px, py) {
    const b = this.b;
    if (!b || px < b.x - 30 || px > b.x + b.w + 30) return (this.i = -1);
    if (this.o.points) {
      let k = -1,
        d = 26;
      this.o.points.forEach(([x, y], i) => {
        const e = Math.hypot(this.X(x) - px, this.Y(y) - py);
        if (e < d) {
          d = e;
          k = i;
        }
      });
      return (this.i = k);
    }
    const [p, q] = this.o.x,
      v = p + ((px - b.x) / b.w) * (q - p);
    let best = -1,
      d = Infinity;
    this.o.xs.forEach((x, i) => {
      const e = Math.abs(x - v);
      if (e < d) {
        d = e;
        best = i;
      }
    });
    return (this.i = best);
  }
  X(v) {
    const [p, q] = this.o.x;
    return this.b.x + ((v - p) / (q - p)) * this.b.w;
  }
  Y(v) {
    const [p, q] = this.o.y;
    return this.b.y + this.b.h * (1 - (v - p) / (q - p));
  }
  /** Where the columns stand on the screen, for a photo that wants to turn into them. */
  columns() {
    this.b = this.box;
    const w = this.width,
      zero = this.Y(0);
    return this.o.cols?.map(([x, y, color, from]) => {
      const a = from === undefined ? zero : this.Y(from);
      return { x: this.X(x) - w / 2, y: Math.min(a, this.Y(y)), w, h: Math.abs(a - this.Y(y)), color };
    });
  }
  /** The same for a chart made of points. A chart made of lines tells where they begin. */
  dots() {
    this.b = this.box;
    const { points, lines } = this.o,
      at = ([x, y], r, fill) => ({ x: this.X(x), y: this.Y(y), r, fill });
    return points ? points.map(p => at(p, this.point, '#8a8d93')) : lines.map(l => at(l.parts[0][0], 4.5, l.color));
  }
  get width() {
    return (this.X(1) - this.X(0)) * (this.o.wide || 1) * 0.74;
  }
  get point() {
    return this.b.n ? 2.6 : 4 * this.S.f;
  }
  /** A name with a piece of its line in front. */
  name(g, text, x, y, color, size = 16) {
    g.font = `600 ${size}px ${FONT}`;
    g.textAlign = 'left';
    g.textBaseline = 'middle';
    g.lineJoin = 'round';
    g.lineWidth = 6;
    g.strokeStyle = '#000';
    g.strokeText(text, x + 24, y);
    g.beginPath();
    g.moveTo(x + 2, y);
    g.lineTo(x + 15, y);
    g.lineCap = 'round';
    g.lineWidth = 4;
    g.strokeStyle = color;
    g.stroke();
    g.fillStyle = '#fff';
    g.fillText(text, x + 24, y);
    return g.measureText(text).width + 24;
  }
  draw(g, u) {
    const b = (this.b = this.box),
      o = this.o,
      S = this.S;
    u = calm ? 1 : u;
    g.font = `400 ${b.n ? 13 : 15 * S.f}px ${FONT}`;
    g.textBaseline = 'middle';
    g.lineWidth = 1;
    for (const [v, t] of o.yt) {
      const y = Math.round(this.Y(v)) + 0.5;
      g.beginPath();
      g.moveTo(b.x, y);
      g.lineTo(b.x + b.w, y);
      g.strokeStyle = v === 0 ? '#54565c' : '#1f2125';
      g.stroke();
      g.fillStyle = '#93959b';
      g.textAlign = 'right';
      g.fillText(t, b.x - 10, y);
    }
    g.textAlign = 'center';
    for (const [v, t] of o.xt.call ? o.xt(b.n) : o.xt) {
      g.fillStyle = '#93959b';
      const L = String(t).split('\n');
      L.forEach((q, i) =>
        g.fillText(
          q,
          this.X(v),
          o.top
            ? b.y - (b.n ? 12 : 18) - (L.length - 1 - i) * (b.n ? 15 : 19)
            : b.y + b.h + (b.n ? 16 : 22) + i * (b.n ? 15 : 19),
        ),
      );
    }
    for (const v of o.cuts || []) {
      g.beginPath();
      g.moveTo(Math.round(this.X(v)) + 0.5, b.y);
      g.lineTo(Math.round(this.X(v)) + 0.5, b.y + b.h);
      g.strokeStyle = '#1f2125';
      g.stroke();
    }
    if (o.cols && !S.held) {
      const w = this.width,
        r = Math.min(3, w / 3);
      o.cols.forEach(([x, y, c, from = 0], i) => {
        const e = clamp(u * 1.7 - (i / o.cols.length) * 0.7, 0, 1),
          a = this.Y(from),
          t = this.Y(mix(from, y, 1 - Math.pow(1 - e, 3))),
          h = a - t;
        if (!h) return;
        g.beginPath();
        if (h > 0) g.roundRect(this.X(x) - w / 2, t, w, h, [r, r, 0, 0]);
        else g.roundRect(this.X(x) - w / 2, a, w, -h, [0, 0, r, r]);
        g.fillStyle = i === this.i ? '#ffb224' : c;
        g.fill();
      });
    }
    if (o.range && u >= 1)
      for (const [x, lo, hi] of o.range)
        for (const [c, w] of [
          ['#000', 6],
          ['#fff', 2],
        ]) {
          g.beginPath();
          g.moveTo(this.X(x), this.Y(lo));
          g.lineTo(this.X(x), this.Y(hi));
          g.strokeStyle = c;
          g.lineWidth = w;
          g.stroke();
        }
    if (o.ceil)
      for (const [i, [x, y]] of o.ceil.entries()) {
        const w = (this.X(1) - this.X(0)) * 0.74,
          e = clamp(u * 1.7 - (i / o.ceil.length) * 0.7, 0, 1),
          t = this.Y(y),
          b0 = this.Y(0);
        g.save();
        g.globalAlpha *= e;
        g.beginPath();
        g.roundRect(this.X(x) - w / 2, t, w, b0 - t, [3, 3, 0, 0]);
        g.strokeStyle = '#8a8d93';
        g.lineWidth = 1.5;
        g.stroke();
        if (e >= 1) {
          g.textAlign = 'center';
          g.fillStyle = '#fff';
          g.font = `600 ${b.n ? 13 : 16 * S.f}px ${FONT}`;
          g.fillText(num(o.cols[i][1]) + '%', this.X(x), this.Y(o.cols[i][1]) - 13);
          g.fillStyle = '#93959b';
          g.font = `400 ${b.n ? 13 : 15 * S.f}px ${FONT}`;
          g.fillText(num(y) + '%', this.X(x), t - 13);
        }
        g.restore();
      }
    if (o.line) {
      const y = Math.round(this.Y(o.line[0])) + 0.5;
      g.save();
      g.setLineDash([5, 6]);
      g.beginPath();
      g.moveTo(b.x, y);
      g.lineTo(b.x + b.w * u, y);
      g.strokeStyle = '#8a8d93';
      g.lineWidth = 1.2;
      g.stroke();
      g.restore();
      if (u >= 1) {
        g.textAlign = 'right';
        g.fillStyle = '#c9c9c6';
        g.fillText(o.line[1], b.x + b.w, y - 14);
      }
    }
    if (u >= 1 || calm) {
      for (const [x, y, text, below] of o.notes || []) {
        const Y = this.Y(y) + (y < 0 || below ? 15 : -14);
        g.font = `600 ${b.n ? 14 : 16 * S.f}px ${FONT}`;
        g.textAlign = 'center';
        g.lineWidth = 6;
        g.strokeStyle = '#000';
        g.lineJoin = 'round';
        const X = clamp(
          this.X(x),
          b.x + g.measureText(text).width / 2 - 10,
          b.x + b.w - g.measureText(text).width / 2 + 10,
        );
        g.strokeText(text, X, Y);
        g.fillStyle = '#fff';
        g.fillText(text, X, Y);
      }
      for (const [x, text, up, left] of o.marks || []) {
        const q = Math.round(this.X(x)) + 0.5,
          y = b.y + (b.n ? up * 0.7 : up) * 1;
        g.beginPath();
        g.moveTo(q, y - 8);
        g.lineTo(q, b.y + b.h);
        g.strokeStyle = '#fff';
        g.lineWidth = 1.5;
        g.stroke();
        g.font = `600 ${b.n ? 14 : 16 * S.f}px ${FONT}`;
        g.textAlign = left ? 'right' : 'left';
        g.lineWidth = 6;
        g.strokeStyle = '#000';
        g.lineJoin = 'round';
        g.strokeText(text, q + (left ? -10 : 10), y);
        g.fillStyle = '#fff';
        g.fillText(text, q + (left ? -10 : 10), y);
      }
    }
    if (o.points && !S.held)
      for (const [i, [x, y]] of o.points.entries()) {
        const e = clamp(u * 1.8 - (x / o.x[1]) * 0.8, 0, 1);
        if (e > 0) {
          g.save();
          g.globalAlpha *= e;
          S.dot(g, this.X(x), this.Y(y), this.point * (i === this.i ? 1.7 : 1), i === this.i ? '#ffb224' : '#8a8d93');
          g.restore();
        }
      }
    g.save();
    g.beginPath();
    g.rect(b.x - 12, b.y - 60, (b.w + 24) * u, b.h + 120);
    g.clip();
    for (const [band, color] of [[o.band, 'rgba(255,255,255,.13)'], ...(o.lines || []).map(l => [l.band, l.shade])]) {
      if (!band) continue;
      g.beginPath();
      band.forEach(([x, l], i) => g[i ? 'lineTo' : 'moveTo'](this.X(x), this.Y(l)));
      band.toReversed().forEach(([x, , h]) => g.lineTo(this.X(x), this.Y(h)));
      g.closePath();
      g.fillStyle = color;
      g.fill();
    }
    g.lineJoin = g.lineCap = 'round';
    for (const l of o.lines || []) {
      if (l.fill)
        for (const p of l.parts) {
          g.beginPath();
          p.forEach(([x, y], i) => g[i ? 'lineTo' : 'moveTo'](this.X(x), this.Y(y)));
          g.lineTo(this.X(p.at(-1)[0]), this.Y(0));
          g.lineTo(this.X(p[0][0]), this.Y(0));
          g.fillStyle = l.fill;
          g.fill();
        }
      for (const p of l.parts) {
        g.beginPath();
        p.forEach(([x, y], i) => g[i ? 'lineTo' : 'moveTo'](this.X(x), this.Y(y)));
        g.strokeStyle = l.color;
        g.lineWidth = b.n ? l.w * 0.8 : l.w;
        if (l.dash) g.setLineDash(l.dash);
        g.stroke();
        g.setLineDash([]);
      }
      if (l.dots)
        for (const p of l.parts)
          for (const [x, y] of p) {
            S.dot(g, this.X(x), this.Y(y), 6.5, '#000');
            S.dot(g, this.X(x), this.Y(y), 4.5, l.color);
          }
    }
    g.restore();
    for (const l of o.lines || [])
      if (l.at) {
        const a = clamp((u - (l.at[0] - o.x[0]) / (o.x[1] - o.x[0])) * 5, 0, 1);
        if (a > 0) {
          g.save();
          g.globalAlpha *= a;
          const [dx, dy] = (b.n && l.offn) || l.off || [0, -20];
          this.name(g, l.name, this.X(l.at[0]) + dx, this.Y(l.at[1]) + dy, l.color, b.n ? 15 : 17 * S.f);
          g.restore();
        }
      }
    if (this.i >= 0 && o.lines && !o.points) {
      // the pointer
      const x = this.X(o.xs[this.i]);
      g.beginPath();
      g.moveTo(x, b.y);
      g.lineTo(x, b.y + b.h);
      g.strokeStyle = '#6b6d73';
      g.lineWidth = 1;
      g.stroke();
      for (const l of o.lines) {
        const p = l.parts.flat().find(q => q[0] === o.xs[this.i]);
        if (p) {
          S.dot(g, x, this.Y(p[1]), 7.5, '#000');
          S.dot(g, x, this.Y(p[1]), 5.5, l.color);
        }
      }
    }
  }
}
