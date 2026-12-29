export const $ = (q, r = document) => r.querySelector(q);
export const TAU = Math.PI * 2;
export const WEEK = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
  MONTH = [
    'January',
    'February',
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'December',
  ];
export const YOU = '#ffb224',
  MACHINE = '#a78bff',
  REAL = '#ffffff',
  GREY = '#777a80';
export const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
export const ease = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
export const out = t => 1 - Math.pow(1 - t, 3);
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
export const mix = (a, b, t) => a + (b - a) * t;
export const num = (v, d = 0) =>
  Number(v).toLocaleString('en-US', { maximumFractionDigits: d, minimumFractionDigits: d });
export const mean = a => a.reduce((s, v) => s + v, 0) / a.length;
export const hhmm = s => {
  s = ((s % 86400) + 86400) % 86400;
  return String(Math.floor(s / 3600)).padStart(2, '0') + ':' + String(Math.floor((s % 3600) / 60)).padStart(2, '0');
};
export const far = m => (m < 995 ? `${Math.round(m / 10) * 10} m` : `${num(m / 1000, 2)} km`);

/** A bicycle from the side, 32 by 20, drawn with one line. The same drawing is in the head of the page. */
const BIKE = new Path2D(
  'M12.6 13.4a5.6 5.6 0 1 1-11.2 0a5.6 5.6 0 1 1 11.2 0M30.6 13.4a5.6 5.6 0 1 1-11.2 0a5.6 5.6 0 1 1 11.2 0M7 13.4h7.6C16.6 10.4 19 8.300 22.500 6.600M14.600 13.400L11.700 4.600M7 13.400L12.800 7.900M9.400 4.400h4.500M25 13.400L21.700 3.300L19.300 2.600M23.200 4.600h4.900v3.500h-3.700',
);
export function bicycle(g, x, y, size = 32, left = false, color = '#fff') {
  g.save();
  g.translate(x, y);
  const k = size / 32;
  g.scale(left ? -k : k, k);
  g.translate(-16, -13);
  g.lineJoin = g.lineCap = 'round';
  g.strokeStyle = 'rgba(0,0,0,.9)';
  g.lineWidth = 6.5;
  g.stroke(BIKE);
  g.strokeStyle = color;
  g.lineWidth = 1.9;
  g.stroke(BIKE);
  g.restore();
}

/** Whole numbers written as text, five bits a character. */
export function dec(s) {
  const o = [];
  for (let i = 0, v = 0, b = 0; i < s.length; i++) {
    const c = s.charCodeAt(i) - 63;
    v |= (c & 31) << b;
    if (c >= 32) b += 5;
    else {
      o.push(v & 1 ? ~(v >> 1) : v >> 1);
      v = 0;
      b = 0;
    }
  }
  return o;
}

/** A way through the city, in metres, that knows how long it is. */
export class Line {
  constructor(p) {
    this.p = p;
    this.n = p.length / 2;
    this.c = new Float32Array(this.n);
    for (let i = 1; i < this.n; i++)
      this.c[i] = this.c[i - 1] + Math.hypot(p[2 * i] - p[2 * i - 2], p[2 * i + 1] - p[2 * i - 1]);
    this.L = this.c[this.n - 1] || 1;
  }
  static read(s, k = 1) {
    const q = dec(s);
    for (let i = 2; i < q.length; i++) q[i] += q[i - 2];
    return new Line(k === 1 ? q : q.map(v => v * k));
  }
  at(d) {
    d = clamp(d, 0, this.L);
    let a = 0,
      b = this.n - 1;
    while (b - a > 1) {
      const m = (a + b) >> 1;
      if (this.c[m] <= d) a = m;
      else b = m;
    }
    const f = (d - this.c[a]) / (this.c[b] - this.c[a] || 1),
      p = this.p;
    return [mix(p[2 * a], p[2 * b], f), mix(p[2 * a + 1], p[2 * b + 1], f), a];
  }
  /** Adds the part between two distances to the current path of a canvas. */
  trace(g, S, from = 0, to = this.L) {
    const a = this.at(from),
      b = this.at(to),
      p = this.p;
    g.moveTo(S.X(a[0]), S.Y(a[1]));
    for (let i = a[2] + 1; i <= b[2]; i++) g.lineTo(S.X(p[2 * i]), S.Y(p[2 * i + 1]));
    g.lineTo(S.X(b[0]), S.Y(b[1]));
  }
  /** One point every so many metres. */
  dots(step) {
    const o = [],
      k = Math.max(1, Math.ceil(this.L / step));
    for (let i = 0; i <= k; i++) o.push(this.at((this.L * i) / k));
    return o;
  }
}

/** Share of the real way that lies within 25 metres of a guess, the same measure as in the study. */
export function overlap(real, guess, tol = 25) {
  const cell = new Map(),
    key = (x, y) => x * 100003 + y;
  for (const [x, y] of guess.dots(12)) {
    const k = key(Math.floor(x / tol), Math.floor(y / tol));
    (cell.get(k) || cell.set(k, []).get(k)).push([x, y]);
  }
  let hit = 0;
  const d = real.dots(15);
  for (const [x, y] of d) {
    const cx = Math.floor(x / tol),
      cy = Math.floor(y / tol);
    let ok = false;
    for (let i = -1; i <= 1 && !ok; i++)
      for (let j = -1; j <= 1 && !ok; j++)
        for (const q of cell.get(key(cx + i, cy + j)) || [])
          if (Math.hypot(q[0] - x, q[1] - y) <= tol) {
            ok = true;
            break;
          }
    hit += ok;
  }
  return (hit / d.length) * 100;
}

/** Text into a panel. Buttons carry data-do, the scene answers. */
export function say(box, html, acts = {}) {
  box.innerHTML = html;
  for (const b of box.querySelectorAll('[data-do]')) b.onclick = () => acts[b.dataset.do](b);
}
/** The one comparison of this page: who came how close. */
export const duel = rows =>
  `<dl class="duel">${rows.map(([name, value, unit, c]) => `<div style="--c:${c}"><dt>${name}</dt><dd>${value}${unit ? `<small>${unit}</small>` : ''}</dd></div>`).join('')}</dl>`;

const tipBox = document.createElement('div');
tipBox.id = 'tip';
document.body.append(tipBox);
export function tip(html, x, y) {
  if (!html) return tipBox.classList.remove('on');
  tipBox.innerHTML = html;
  tipBox.classList.add('on');
  const w = tipBox.offsetWidth,
    h = tipBox.offsetHeight;
  tipBox.style.left = clamp(x + 16, 8, innerWidth - w - 8) + 'px';
  tipBox.style.top = clamp(y - h - 14, 8, innerHeight - h - 8) + 'px';
}
