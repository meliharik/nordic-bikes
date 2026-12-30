import { $, calm, clamp, mix, ease, out, TAU } from './lib.js';

const MS = { fade: 700, columns: 1600, dots: 1800, streets: 1900, tunnel: 1500, lights: 2300 };
const step = (p, a, b) => clamp((p - a) / (b - a), 0, 1);
const canvas = (w, h) => Object.assign(document.createElement('canvas'), { width: Math.ceil(w), height: Math.ceil(h) });

/** The way from a photo into the screen after it, and back again. Every photo takes its own:
 *
 *  columns  the photo is cut into strips, and every strip becomes a column of the chart
 *  dots     the photo falls into pieces, and every piece becomes a stand. Whole photos become the points where lines begin
 *  streets  the photo drains away until it is left only in the streets of the map
 *  tunnel   straight ahead through the photo and out on the other side
 *  lights   only the lights of the photo stay, and they fly to where the next screen needs them
 *  fade     every other way in or out
 *
 *  Each of them is a function of one number: 0 is the photo, 1 is the other screen. */
export class Passage {
  constructor(S) {
    this.S = S;
    this.g = $('#cut').getContext('2d');
    this.pic = canvas(1, 1);
    this.kind = this.key = null;
    this.fine = true; // as sharp as the screen, unless the computer is too slow for that
    this.late = 0;
  }
  get ms() {
    return MS[this.kind];
  }
  /** While pieces of the photo stand in for columns or stands, the screen itself leaves them out. */
  get held() {
    return this.kind === 'columns' || this.kind === 'dots';
  }
  is(photo, other) {
    return this.kind && this.photo === photo && this.other === other;
  }
  begin(photo, other, kind) {
    const S = this.S,
      goal = kind === 'lights' ? S.lights(other.el) : other[kind]?.();
    if ((kind === 'columns' || kind === 'dots') && !goal?.length) kind = 'fade';
    Object.assign(this, { photo, other, kind, goal, late: 0 });
    if (kind === 'fade') this.draw = p => this.next(p, p, 1);
    else this.prepare();
    document.body.classList.toggle('cut', kind !== 'fade');
  }
  /** The next words wait until the photo has made room for them, however fast or slow the computer is. */
  words(p, goal) {
    const doors = this.photo?.strips, // photos from edge to edge, also where the words will be
      wait = this.kind && this.kind !== 'fade' && (goal ? p < (doors ? 0.46 : 0.13) : doors && p > 0.6);
    document.body.classList.toggle('wait', !!wait);
  }
  prepare() {
    const S = this.S,
      c = this.g.canvas,
      d = (this.d = this.fine ? S.dpr : 1);
    c.width = Math.round(S.W * d);
    c.height = Math.round(S.H * d);
    Object.assign(this, this.paint(this.photo, d));
    this.draw = this[this.kind](this.goal);
  }
  /** The photo screen as a picture, and what is known about it: its area, its focus, its strips and the dark beside it. */
  paint(scene, d = this.fine ? this.S.dpr : 1) {
    const { S } = this,
      key = [scene.id, S.W, S.H, d, $('.panel', scene.el).offsetTop].join();
    if (this.key !== key) {
      this.still = S.photos.still(scene, this.pic, d);
      this.key = S.photos.loaded(scene) ? key : null;
    }
    return this.still;
  }
  /** Painting and measuring take a moment, so they are done while somebody reads the words beside the photo. The way on
   *  can then begin at once. */
  rest(scene) {
    const { S } = this,
      next = S.scenes[S.scenes.indexOf(scene) + 1];
    clearTimeout(this.soon);
    if (!scene.photo || !scene.way || calm) return;
    this.soon = setTimeout(() => {
      if (this.kind || S.now !== scene) return;
      const { area } = this.paint(scene);
      if (scene.way === 'streets') this.far(next.view(), area); // every map after a photo tells where it will be
    }, 700);
  }
  /** Three slow pictures in a row, and from then on everything is painted with fewer points. */
  watch(ms) {
    this.late = ms > 45 ? this.late + 1 : 0;
    if (this.late < 3 || !this.fine || this.kind === 'fade' || this.S.dpr <= 1) return;
    this.fine = false;
    this.prepare();
  }
  end() {
    if (!this.kind) return;
    this.kind = null;
    this.g.canvas.width = this.g.canvas.height = 1;
    this.next(1, 1, 1);
    document.body.classList.remove('cut', 'wait');
  }
  /** How much of the other screen can be seen: its map, and what is drawn on it. */
  next(map, over, size = 1) {
    const f = this.focus || { x: 0, y: 0 };
    for (const [id, a] of [
      ['#stage', map],
      ['#over', over],
    ]) {
      const s = $(id).style;
      s.opacity = a;
      s.visibility = a > 0 ? 'visible' : 'hidden';
      s.transform = size === 1 ? '' : `scale(${size})`;
      s.transformOrigin = `${f.x}px ${f.y}px`;
    }
  }
  clear() {
    const { g, d } = this;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalAlpha = 1;
    g.globalCompositeOperation = 'source-over';
    g.clearRect(0, 0, g.canvas.width, g.canvas.height);
    g.setTransform(d, 0, 0, d, 0, 0);
    return g;
  }
  /** On a phone the photo reaches down to where the next words begin, so it has to make room for them. */
  trim(p) {
    const { S, g, kind } = this;
    if (!S.narrow || kind === 'fade') return;
    const y = $('.panel', this.other.el).offsetTop - 12,
      a = this.photo.strips ? step(p, 0.26, 0.5) : step(p, 0.02, 0.22),
      e = g.createLinearGradient(0, y - 40, 0, y);
    e.addColorStop(0, 'rgba(0,0,0,0)');
    e.addColorStop(1, `rgba(0,0,0,${a})`);
    g.globalCompositeOperation = 'destination-out';
    g.globalAlpha = 1;
    g.fillStyle = e;
    g.fillRect(0, y - 40, S.W, S.H);
  }
  /** The photo as it was, under its pieces. */
  under(a) {
    if (a <= 0) return;
    this.g.globalAlpha = a;
    this.g.drawImage(this.pic, 0, 0, this.S.W, this.S.H);
    this.g.globalAlpha = 1;
  }
  /** A part of the photo in another place, in its own size. */
  piece(sx, sy, w, h, x, y) {
    const { pic, S, d } = this;
    sx = clamp(sx, 0, S.W - w);
    sy = clamp(sy, 0, S.H - h);
    this.g.drawImage(pic, sx * d, sy * d, w * d, h * d, x, y, w, h);
  }
  /** The same part of the photo, but as small or large as its new place. */
  cover(cx, cy, w, h, W, H, x, y) {
    const { pic, d } = this,
      k = Math.max(W / w, H / h);
    this.g.drawImage(pic, (cx - W / k / 2) * d, (cy - H / k / 2) * d, (W / k) * d, (H / k) * d, x, y, W, H);
  }

  /** A picture of the page as the page shows it: it fills its box, and the style sheet says which part is seen. */
  fill(img, x, y, w, h) {
    const k = Math.max(w / img.naturalWidth, h / img.naturalHeight),
      [u, v] = getComputedStyle(img)
        .objectPosition.split(' ')
        .map(q => parseFloat(q) / 100);
    this.g.drawImage(img, (img.naturalWidth - w / k) * u, (img.naturalHeight - h / k) * v, w / k, h / k, x, y, w, h);
  }

  columns(goal) {
    const { area: a } = this,
      n = goal.length,
      from =
        this.strips?.length === n
          ? this.strips
          : goal.map((_, i) => ({ x: a.x + (i * a.w) / n, y: a.y, w: a.w / n, h: a.h }));
    return p => {
      const g = this.clear();
      this.next(step(p, 0.2, 0.8), step(p, 0.45, 0.9));
      this.under(1 - step(p, 0, 0.22));
      goal.forEach((t, i) => {
        const s = from[i],
          q = ease(step(p, (0.34 * i) / n, 0.62 + (0.34 * i) / n)),
          w = mix(s.w + 0.6, t.w, q),
          h = mix(s.h, t.h, q),
          x = mix(s.x, t.x, q),
          y = mix(s.y, t.y, q),
          flat = step(q, 0.72, 1);
        if (w < 0.2 || h < 0.2) return;
        this.piece(s.x + (s.w - w) / 2, s.y + (s.h - h) * 0.55, w, h, x, y);
        if (flat > 0) {
          g.globalAlpha = flat;
          if (t.img?.naturalWidth) this.fill(t.img, x, y, w, h);
          else {
            g.fillStyle = t.color;
            g.fillRect(x, y, w, h);
          }
          g.globalAlpha = 1;
        }
      });
    };
  }

  dots(goal) {
    const { area: a, focus: f } = this,
      n = goal.filter(t => !t.plain).length,
      cols = Math.max(1, Math.round(Math.sqrt((n * a.w) / a.h))),
      rows = Math.ceil(n / cols),
      list = [],
      plain = goal.filter(t => t.plain),
      far = Math.hypot(a.w, a.h),
      whole = this.strips?.length === n;
    if (whole)
      this.strips.forEach((s, i) =>
        list.push({ t: goal[i], x: s.x + s.w / 2, y: s.y + s.h / 2, w: s.w, h: s.h, late: i * 0.07 }),
      );
    const byX = goal.filter(t => !t.plain).sort((p, q) => p.x - q.x); // neighbours in the photo stay neighbours on the map
    for (let c = 0; c < cols && !whole; c++) {
      const col = byX.slice(c * rows, (c + 1) * rows).sort((p, q) => p.y - q.y),
        w = a.w / Math.ceil(n / rows),
        h = a.h / col.length;
      col.forEach((t, r) => {
        const x = a.x + (c + 0.5) * w,
          y = a.y + (r + 0.5) * h;
        list.push({ t, x, y, w, h, late: 0.32 * (1 - Math.hypot(x - f.x, y - f.y) / far) });
      });
    }
    if (!whole) list.sort((p, q) => q.t.r - p.t.r);
    return p => {
      const g = this.clear();
      this.next(step(p, 0.15, 0.7), step(p, 0.4, 0.85));
      this.under(1 - step(p, 0, 0.2));
      const show = (t, X, Y, a) => {
        g.globalAlpha = a;
        this.S.dot(g, X, Y, t.r, t.fill);
        if (t.ring) this.S.ring(g, X, Y, t.r, t.ring, t.line);
        g.globalAlpha = 1;
      };
      if (p > 0.7) for (const t of plain) show(t, t.x, t.y, step(p, 0.7, 1));
      for (const { t, x, y, w, h, late } of list) {
        const q = ease(step(p, late, 0.66 + late)),
          W = mix(w + 0.6, t.r * 2, q),
          H = mix(h + 0.6, t.r * 2, q),
          X = mix(x, t.x, q),
          Y = mix(y, t.y, q),
          round = (Math.min(W, H) / 2) * step(q, 0, 0.35),
          flat = step(q, 0.8, 1);
        if (flat < 1) {
          g.save();
          g.globalAlpha = 1 - flat;
          g.beginPath();
          g.roundRect(X - W / 2, Y - H / 2, W, H, round);
          g.clip();
          if (whole) this.cover(x, y, w, h, W, H, X - W / 2, Y - H / 2);
          else this.piece(x - W / 2, y - H / 2, W, H, X - W / 2, Y - H / 2);
          g.restore();
        }
        if (flat > 0) show(t, X, Y, flat);
      }
    };
  }

  /** How far every point of the screen is from the next street, for a camera. Small streets count a little less. */
  far(cam, a) {
    const { S } = this,
      key = [cam.x, cam.y, cam.k, S.W, S.H].join();
    if (this.field?.key === key) return this.field;
    const k = S.narrow ? 0.8 : Math.min(0.55, 760 / S.W),
      w = Math.ceil(S.W * k),
      h = Math.ceil(S.H * k),
      m = canvas(w, h).getContext('2d', { willReadFrequently: true }),
      z = cam.k * k,
      from = (path, line) => {
        m.setTransform(1, 0, 0, 1, 0, 0);
        m.clearRect(0, 0, w, h);
        m.setTransform(z, 0, 0, z, k * (S.W / 2 - cam.x * cam.k), k * (S.H / 2 + cam.y * cam.k));
        m.strokeStyle = '#fff';
        m.lineWidth = line / z;
        m.stroke(path);
        return distance(m.getImageData(0, 0, w, h).data, w, h);
      },
      [main, small] = S.streets.kinds,
      near = from(main, 1.4),
      side = from(small, 1);
    let top = 0;
    for (let y = 0, i = 0; y < h; y++)
      for (let x = 0; x < w; x++, i++) {
        near[i] = Math.min(near[i] / k, (side[i] / k) * 1.25 + 5, 95); // far from every street it all goes at once
        if (x / k > a.x && y / k > a.y && y / k < a.y + a.h && near[i] > top) top = near[i];
      }
    return (this.field = { key, near, top, w, h, k });
  }

  /** The photo is seen through the streets of the map. First they are as wide as everything between them, then they
   *  get narrower, the small ones faster than the main ones, until only the map is left. */
  streets() {
    const { S, area: a } = this,
      { near, top, w, h, k } = this.far(S.cam, a),
      mask = canvas(w, h),
      m = mask.getContext('2d'),
      img = m.createImageData(w, h),
      px = new Uint32Array(img.data.buffer);
    return p => {
      const q = step(p, 0, 0.84),
        width = q < 1 ? (top + 3) * Math.pow(1 - q, 2.6) + 1.1 * (1 - q) : -1,
        soft = mix(0.16, 0.75, step(p, 0.1, 0.6));
      for (let i = 0; i < near.length; i++) {
        const v = (width - near[i]) * soft + 0.6;
        px[i] = v <= 0 ? 0 : v >= 1 ? 0xffffffff : (((v * 255) | 0) << 24) | 0xffffff;
      }
      m.putImageData(img, 0, 0);
      const g = this.clear();
      this.next(step(p, 0.55, 0.95), step(p, 0.75, 1));
      g.globalAlpha = 1 - step(p, 0.82, 1);
      g.drawImage(mask, 0, 0, w / k, h / k);
      g.globalAlpha = 1;
      g.globalCompositeOperation = 'source-in';
      g.drawImage(this.pic, 0, 0, S.W, S.H);
      g.globalCompositeOperation = 'source-atop'; // thin lines need more light than a whole photo
      g.fillStyle = `rgba(255,244,214,${0.42 * step(p, 0.5, 0.75)})`;
      g.fillRect(a.x, a.y, a.w, a.h);
    };
  }

  tunnel() {
    const { S, focus: f } = this,
      far = Math.hypot(Math.max(f.x, S.W - f.x), Math.max(f.y, S.H - f.y));
    return p => {
      const g = this.clear(),
        e = p * p * (1.6 - 0.6 * p),
        hole = far * 1.7 * Math.pow(step(p, 0.12, 1), 2.4),
        size = mix(0.35, 1, out(step(p, 0.12, 1)));
      this.next(step(p, 0.2, 0.75), step(p, 0.3, 0.85), size);
      for (let i = 0; i < 3; i++) {
        const z = Math.exp(e * 2.5 * (1 + i * 0.045)); // three pictures on top of each other are the speed
        g.save();
        g.globalAlpha = i ? 0.5 / i : 1;
        g.translate(f.x, f.y);
        g.scale(z, z);
        g.translate(-f.x, -f.y);
        g.drawImage(this.pic, 0, 0, S.W, S.H);
        g.restore();
        if (p === 0) break;
      }
      this.dark?.(g); // the text stays readable
      if (hole > 0.5) {
        const r = g.createRadialGradient(f.x, f.y, hole * 0.35, f.x, f.y, hole);
        r.addColorStop(0, '#000');
        r.addColorStop(1, 'rgba(0,0,0,0)');
        g.globalCompositeOperation = 'destination-out';
        g.fillStyle = r;
        g.fillRect(0, 0, S.W, S.H);
      }
    };
  }

  lights(goal) {
    const { S, area: a, pic } = this,
      N = S.narrow ? 700 : 1500,
      w = 360,
      h = Math.round((w * S.H) / S.W),
      small = canvas(w, h).getContext('2d', { willReadFrequently: true });
    small.drawImage(pic, 0, 0, w, h);
    const d = small.getImageData(0, 0, w, h).data,
      sum = new Float32Array(w * h + 1),
      list = [];
    for (let i = 0; i < w * h; i++) {
      const x = ((i % w) / w) * S.W,
        l = (0.21 * d[4 * i] + 0.72 * d[4 * i + 1] + 0.07 * d[4 * i + 2]) / 255;
      sum[i + 1] = sum[i] + (x > a.x + 20 ? Math.pow(l, 2.2) : 0); // bright places give more points
    }
    let seed = 7;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (let j = 0, i = 0; j < N; j++) {
      const v = ((j + rnd()) / N) * sum[w * h];
      while (i < w * h - 1 && sum[i + 1] < v) i++;
      const c = [d[4 * i], d[4 * i + 1], d[4 * i + 2]],
        up = Math.min(3, 245 / Math.max(60, ...c));
      list.push({
        x: (((i % w) + rnd()) / w) * S.W,
        y: ((((i / w) | 0) + rnd()) / h) * S.H,
        color: `rgb(${c.map(q => (q * up) | 0)})`,
        late: rnd(),
        bend: rnd() - 0.5,
        size: 0.8 + rnd() * 1.1,
      });
    }
    const to = Array.from({ length: N }, (_, j) => goal[Math.floor((j / N) * goal.length)]);
    const side = q => q.x + q.y * 0.35;
    list.sort((p, q) => side(p) - side(q));
    to.sort((p, q) => p[0] + p[1] * 0.35 - q[0] - q[1] * 0.35);
    list.forEach((q, j) => (q.to = to[j]));
    return p => {
      const g = this.clear();
      this.next(step(p, 0.3, 0.8), step(p, 0.72, 0.98));
      this.under(Math.pow(1 - step(p, 0.02, 0.4), 1.6));
      g.globalCompositeOperation = 'lighter';
      const a = step(p, 0.02, 0.2) * (1 - step(p, 0.84, 1));
      for (const q of list) {
        const e = ease(step(p, 0.16 + q.late * 0.24, 0.6 + q.late * 0.24)),
          s = Math.sin(e * Math.PI) * 90 * q.bend,
          x = mix(q.x, q.to[0], e) + s,
          y = mix(q.y, q.to[1], e) - Math.abs(s) * 0.8;
        g.fillStyle = q.color;
        g.globalAlpha = a * 0.22;
        g.beginPath();
        g.arc(x, y, q.size * 3, 0, TAU);
        g.fill();
        g.globalAlpha = a;
        g.beginPath();
        g.arc(x, y, q.size, 0, TAU);
        g.fill();
      }
    };
  }
}

/** How far every point is from the nearest bright one, exactly, first along the columns and then along the rows. */
function distance(d, w, h) {
  const F = new Float32Array(w * h),
    n = Math.max(w, h),
    f = new Float32Array(n),
    v = new Int32Array(n),
    z = new Float32Array(n + 1);
  for (let i = 0; i < w * h; i++) F[i] = d[4 * i + 3] > 90 ? 0 : 1e8;
  const pass = (from, by, m) => {
    let k = 0;
    for (let q = 0; q < m; q++) f[q] = F[from + q * by];
    v[0] = 0;
    z[0] = -1e9;
    z[1] = 1e9;
    for (let q = 1; q < m; q++) {
      let s = (f[q] + q * q - f[v[k]] - v[k] * v[k]) / (2 * q - 2 * v[k]);
      while (s <= z[k]) {
        k--;
        s = (f[q] + q * q - f[v[k]] - v[k] * v[k]) / (2 * q - 2 * v[k]);
      }
      v[++k] = q;
      z[k] = s;
      z[k + 1] = 1e9;
    }
    k = 0;
    for (let q = 0; q < m; q++) {
      while (z[k + 1] < q) k++;
      F[from + q * by] = (q - v[k]) * (q - v[k]) + f[v[k]];
    }
  };
  for (let x = 0; x < w; x++) pass(x, w, h);
  for (let y = 0; y < h; y++) pass(y * w, 1, w);
  for (let i = 0; i < w * h; i++) F[i] = Math.sqrt(F[i]);
  return F;
}
