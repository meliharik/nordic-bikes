import { $, dec, ease, clamp, mix, calm, Line, TAU } from './lib.js';
import { Photos } from './photo.js';
import { Passage } from './passage.js';

/** Streets as a graph one can ride on. */
export class Streets {
  constructor(d) {
    const q = dec(d.nodes),
      e = dec(d.edges),
      n = (this.n = d.n);
    this.x = new Float32Array(n);
    this.y = new Float32Array(n);
    for (let i = 0, x = 0, y = 0; i < n; i++) {
      this.x[i] = x += q[2 * i];
      this.y[i] = y += q[2 * i + 1];
    }
    this.kinds = [new Path2D(), new Path2D(), new Path2D()];
    const A = [],
      B = [],
      L = [],
      M = [];
    for (let i = 0, k = 0, a = 0; i < d.m; i++) {
      a += e[k++];
      const b = a + e[k++],
        c = e[k++],
        kind = c >> 6,
        m = c & 63,
        mid = [];
      let x = this.x[a],
        y = this.y[a],
        len = 0;
      const path = this.kinds[kind];
      path.moveTo(x, -y);
      for (let j = 0; j < m; j++) {
        const nx = x + e[k++],
          ny = y + e[k++];
        len += Math.hypot(nx - x, ny - y);
        x = nx;
        y = ny;
        mid.push(x, y);
        path.lineTo(x, -y);
      }
      len += Math.hypot(this.x[b] - x, this.y[b] - y);
      path.lineTo(this.x[b], -this.y[b]);
      A.push(a);
      B.push(b);
      L.push((len || 1) * (kind === 2 ? 1.4 : 1));
      M.push(mid); // courtyards and footpaths only when they really help
    }
    this.L = L;
    this.M = M;
    this.A = A;
    this.B = B;
    const deg = new Uint32Array(n + 1);
    for (let i = 0; i < A.length; i++) {
      deg[A[i] + 1]++;
      deg[B[i] + 1]++;
    }
    for (let i = 0; i < n; i++) deg[i + 1] += deg[i];
    this.start = deg;
    const at = deg.slice();
    this.to = new Uint32Array(A.length * 2);
    this.by = new Uint32Array(A.length * 2);
    for (let i = 0; i < A.length; i++) {
      this.to[at[A[i]]] = B[i];
      this.by[at[A[i]]++] = i;
      this.to[at[B[i]]] = A[i];
      this.by[at[B[i]]++] = i;
    }
    this.grid = new Map();
    for (let i = 0; i < n; i++) {
      const k = this.key(this.x[i], this.y[i]);
      (this.grid.get(k) || this.grid.set(k, []).get(k)).push(i);
    }
  }
  key(x, y) {
    return Math.floor(x / 150) * 100003 + Math.floor(y / 150);
  }
  near(x, y) {
    let best = -1,
      d = Infinity;
    for (let r = 1; r < 12 && (best < 0 || r < 3); r++)
      for (let i = -r; i <= r; i++)
        for (let j = -r; j <= r; j++)
          for (const n of this.grid.get(this.key(x + i * 150, y + j * 150)) || []) {
            const q = Math.hypot(this.x[n] - x, this.y[n] - y);
            if (q < d) {
              d = q;
              best = n;
            }
          }
    return best;
  }
  /** Shortest ways from one corner to all others. */
  tree(s) {
    const D = new Float64Array(this.n).fill(Infinity),
      from = new Int32Array(this.n).fill(-1),
      via = new Int32Array(this.n).fill(-1),
      H = [s],
      K = [0];
    D[s] = 0;
    const up = i => {
      while (i) {
        const p = (i - 1) >> 1;
        if (K[p] <= K[i]) break;
        [K[p], K[i]] = [K[i], K[p]];
        [H[p], H[i]] = [H[i], H[p]];
        i = p;
      }
    };
    const down = i => {
      for (;;) {
        let c = 2 * i + 1;
        if (c >= H.length) break;
        if (c + 1 < H.length && K[c + 1] < K[c]) c++;
        if (K[i] <= K[c]) break;
        [K[c], K[i]] = [K[i], K[c]];
        [H[c], H[i]] = [H[i], H[c]];
        i = c;
      }
    };
    while (H.length) {
      const u = H[0],
        d = K[0],
        hu = H.pop(),
        kd = K.pop();
      if (H.length) {
        H[0] = hu;
        K[0] = kd;
        down(0);
      }
      if (d > D[u]) continue;
      for (let e = this.start[u]; e < this.start[u + 1]; e++) {
        const v = this.to[e],
          w = d + this.L[this.by[e]];
        if (w < D[v]) {
          D[v] = w;
          from[v] = u;
          via[v] = this.by[e];
          H.push(v);
          K.push(w);
          up(H.length - 1);
        }
      }
    }
    return { from, via, D };
  }
  way(tree, t) {
    const o = [];
    for (let v = t; v >= 0; v = tree.from[v]) {
      o.push(this.x[v], this.y[v]);
      const e = tree.via[v];
      if (e < 0) break;
      const m = this.M[e],
        back = this.A[e] === v; // the middle points are kept from the lower corner on
      for (let i = 0; i < m.length; i += 2) {
        const j = back ? i : m.length - 2 - i;
        o.push(m[j], m[j + 1]);
      }
    }
    const r = [];
    for (let i = o.length - 2; i >= 0; i -= 2) r.push(o[i], o[i + 1]);
    return r;
  }
}

/** Streets that are only looked at: main ones and small ones, each as one long path. */
class Plain {
  constructor(d) {
    this.kinds = [d.major, d.minor].map(L => {
      const p = new Path2D();
      for (const l of L) {
        const q = Line.read(l).p;
        p.moveTo(q[0], -q[1]);
        for (let i = 2; i < q.length; i += 2) p.lineTo(q[i], -q[i + 1]);
      }
      return p;
    });
  }
}

/** One map of the city that never leaves the screen. Scenes fly over it and draw on top. */
export class Stage {
  constructor(D) {
    D.map ||= { major: [], minor: [], water: [] };
    this.streets = D.map.nodes ? new Streets(D.map) : new Plain(D.map);
    this.stands = (D.stands || []).map(([name, x, y, z, n]) => ({ name, x, y, z, n }));
    this.skip = new Set(D.night ? [D.night.stand] : []);
    this.inner =
      D.view || this.stands.filter((s, k) => !this.skip.has(k) && Math.hypot(s.x, s.y) < 3300).map(s => [s.x, s.y]);
    this.back = $('#map').getContext('2d');
    this.light = $('#light').getContext('2d');
    this.front = $('#over').getContext('2d');
    this.water = new Path2D();
    for (const g of D.map.water)
      for (const ring of g) {
        const p = Line.read(ring).p;
        this.water.moveTo(p[0], -p[1]);
        for (let i = 2; i < p.length; i += 2) this.water.lineTo(p[i], -p[i + 1]);
        this.water.closePath();
      }
    this.cam = { x: 0, y: 0, k: 0.1 };
    this.scenes = [];
    this.now = null;
    this.p = 1;
    this.size();
    this.photos = new Photos(this, D.photos || {});
    this.passage = new Passage(this);
    let w = innerWidth;
    addEventListener('resize', () => {
      if (innerWidth !== w || !matchMedia('(pointer: coarse)').matches) {
        w = innerWidth;
        this.size();
        this.scenes.forEach(s => s.resize?.());
        this.passage.end();
        if (this.now?.photo) {
          if (!this.now.strips) this.photos.on(this.now.photo, this.now.el);
          this.p = 0;
        } else this.p = 1;
        this.passage.next(this.p, this.p);
        this.now?.look?.(true);
        this.wake();
      }
    });
  }
  size() {
    const r = $('#map').getBoundingClientRect();
    this.W = r.width;
    this.H = r.height;
    this.dpr = Math.min(2, devicePixelRatio || 1);
    if (this.trip) {
      this.cam = { ...this.trip.b };
      this.trip = null;
    }
    for (const g of [this.back, this.light, this.front]) {
      g.canvas.width = Math.round(this.W * this.dpr);
      g.canvas.height = Math.round(this.H * this.dpr);
    }
    this.f = this.narrow ? 1 : parseFloat(getComputedStyle(document.body).fontSize) / 19;
    this.moved = true; // words on the map grow with the words in the text
  }
  get narrow() {
    return this.W <= 860;
  }
  X(x) {
    return this.W / 2 + (x - this.cam.x) * this.cam.k;
  }
  Y(y) {
    return this.H / 2 - (y - this.cam.y) * this.cam.k;
  }
  world(px, py) {
    return [this.cam.x + (px - this.W / 2) / this.cam.k, this.cam.y - (py - this.H / 2) / this.cam.k];
  }
  /** The part of the screen that no text needs. */
  room(section) {
    const p = section && $('.panel', section),
      h = innerHeight;
    if (this.narrow) return { x: 16, y: 44, w: this.W - 32, h: Math.max(170, (p ? p.offsetTop : h * 0.5) - 44 - 18) }; // above the text
    const l = p ? p.offsetLeft + p.offsetWidth + 56 : 40;
    return { x: l, y: 92, w: this.W - l - 56, h: h - 92 - 48 };
  }
  /** Where the camera must be to show some points inside a part of the screen. */
  fit(pts, box, max = 0.3, pad = 34) {
    let a = Infinity,
      b = -Infinity,
      c = Infinity,
      d = -Infinity;
    for (const [x, y] of pts) {
      a = Math.min(a, x);
      b = Math.max(b, x);
      c = Math.min(c, y);
      d = Math.max(d, y);
    }
    const k = Math.min(max, (box.w - 2 * pad) / Math.max(1, b - a), (box.h - 2 * pad) / Math.max(1, d - c));
    return {
      x: (a + b) / 2 - (box.x + box.w / 2 - this.W / 2) / k,
      y: (c + d) / 2 + (box.y + box.h / 2 - this.H / 2) / k,
      k,
    };
  }
  fly(to, ms = 1300) {
    if (calm || ms <= 0 || this.jump) {
      this.cam = { ...to };
      this.trip = null;
      this.moved = true;
    } else
      this.trip = {
        a: { ...this.cam },
        b: to,
        t: performance.now(),
        ms,
        pics: [this.snap(this.cam, 0), this.snap(to, 1)],
      };
    this.wake();
  }
  get flying() {
    return !!this.trip;
  }
  show(scene) {
    if (this.now === scene) return;
    const was = this.now,
      body = document.body.classList;
    was?.leave?.();
    this.now = scene;
    document.body.dataset.scene = scene.id;
    body.toggle('photo', !!scene.photo);
    body.toggle('flat', !!scene.sheet);
    if (scene.photo) {
      if (scene.strips) this.photos.off();
      else this.photos.on(scene.photo, scene.el, !was || !!was.photo);
      body.toggle('doors', !!scene.strips);
    } else {
      this.back.canvas.style.opacity = scene.dim ?? 1;
      $('#shade').style.opacity = scene.shade ?? 1;
    }
    this.cross(was, scene);
    this.wake();
  }
  /** From one screen to the next. Between a photo and anything else the photo decides how. */
  cross(was, scene) {
    const photo = scene.photo ? scene : was?.photo ? was : null,
      other = photo === scene ? was : scene,
      pass = this.passage;
    if (!photo || calm || !was || other.photo) {
      pass.end();
      this.p = scene.photo ? 0 : 1;
      if (this.p) document.body.classList.remove('doors');
      scene.enter?.();
      pass.rest(scene);
      return pass.next(this.p, this.p);
    }
    if (pass.is(photo, other)) {
      pass.words(this.p, photo !== scene);
      return scene.enter?.(true); // turned round halfway
    }
    pass.end();
    const near = this.scenes.indexOf(other) === this.scenes.indexOf(photo) + 1,
      kind = (near && photo.way) || 'fade';
    this.jump = kind !== 'fade'; // the pieces need to know where they are going, so there is no flight
    scene.enter?.(this.jump);
    if (this.trip && this.jump) this.land();
    this.jump = false;
    this.p = scene.photo ? 1 : 0;
    pass.begin(photo, other, kind);
    pass.words(this.p, photo !== scene);
    pass.draw(this.p);
  }
  /** The end of a flight, at once. */
  land() {
    this.cam = { ...this.trip.b };
    this.trip = null;
    this.moved = true;
  }
  get held() {
    return this.p < 1 && this.passage.held;
  }
  /** Where the lights of a photo go: to the stands of the city that are not behind the text. */
  lights(section) {
    const r = this.room(section),
      x = this.narrow ? 0 : r.x - 30,
      y = this.narrow ? r.y + r.h : this.H;
    return this.stands
      .filter(s => s.n > 0)
      .map(s => [this.X(s.x), this.Y(s.y)])
      .filter(q => q[0] > x && q[0] < this.W && q[1] > 0 && q[1] < y);
  }
  wake() {
    if (!this.run) {
      this.run = true;
      this.last = performance.now();
      requestAnimationFrame(t => this.tick(t));
    }
  }
  tick(t) {
    const dt = Math.min(50, Math.max(0, t - this.last));
    if (this.passage.kind) this.passage.watch(t - this.last);
    this.last = t;
    let busy = false;
    if (this.trip) {
      const { a, b, t: t0, ms } = this.trip,
        u = clamp((t - t0) / ms, 0, 1),
        e = ease(u);
      const k = Math.exp(mix(Math.log(a.k), Math.log(b.k), e)),
        f = Math.abs(b.k - a.k) < 1e-6 ? e : (1 / k - 1 / a.k) / (1 / b.k - 1 / a.k);
      this.cam = { k, x: mix(a.x, b.x, f), y: mix(a.y, b.y, f) };
      busy = true;
      if (u < 1) this.glide(e);
      else {
        this.copy(this.trip.pics[1], this.back);
        this.seen = { ...b };
        this.trip = null;
        this.moved = false;
      }
    }
    const goal = this.now?.photo ? 0 : 1;
    if (this.passage.kind) {
      this.p = clamp(this.p + (goal ? dt : -dt) / this.passage.ms, 0, 1);
      busy = true;
    }
    if (this.moved && !this.trip) {
      this.city();
      this.seen = { ...this.cam };
      this.moved = false;
    }
    const g = this.front;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, g.canvas.width, g.canvas.height);
    g.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
    for (const s of this.scenes) {
      const goal = s === this.now ? 1 : 0;
      s.a = calm ? goal : s.a + clamp(goal - (s.a || 0), -dt / 420, dt / 520);
      if (!(s.a > 0)) {
        s.a = 0;
        if (goal) busy = true;
        continue;
      }
      if (s.a !== goal) busy = true;
      g.save();
      g.globalAlpha = s.a;
      g.lineCap = g.lineJoin = 'round';
      if (s.draw(g, t, dt)) busy = true;
      g.restore();
    }
    if (this.narrow && this.low && !this.now?.photo) {
      // on a phone the picture ends softly above the text
      const e = g.createLinearGradient(0, this.low - 26, 0, this.low);
      e.addColorStop(0, 'rgba(0,0,0,0)');
      e.addColorStop(1, '#000');
      g.save();
      g.globalCompositeOperation = 'destination-out';
      g.fillStyle = e;
      g.fillRect(0, this.low - 26, this.W, this.H);
      g.restore();
    }
    const text = !this.narrow && !this.now?.photo && !this.now?.sheet && $('section.now .panel'); // nothing is drawn under the text
    if (text) {
      const x = text.offsetLeft + text.offsetWidth,
        e = g.createLinearGradient(x + 4, 0, x + 40, 0);
      e.addColorStop(0, '#000');
      e.addColorStop(1, 'rgba(0,0,0,0)');
      g.save();
      g.globalCompositeOperation = 'destination-out';
      g.fillStyle = e;
      g.fillRect(0, 0, x + 40, this.H);
      g.restore();
    }
    if (this.passage.kind) {
      if (this.p === goal) {
        this.passage.end();
        this.passage.rest(this.now);
        if (goal) document.body.classList.remove('doors');
      } else {
        this.passage.draw(this.p);
        this.passage.trim(this.p);
        this.passage.words(this.p, goal);
      }
      if (this.p === 0) this.passage.next(0, 0);
    }
    if (busy) requestAnimationFrame(u => this.tick(u));
    else this.run = false;
  }
  /** The map as a picture, seen by some camera. */
  snap(cam, i) {
    const c = ((this.pics ||= [])[i] ||= document.createElement('canvas')),
      b = this.back.canvas;
    c.width = b.width;
    c.height = b.height;
    c.cam = { ...cam };
    const g = c.getContext('2d'),
      was = this.seen;
    if (was && !this.moved && was.x === cam.x && was.y === cam.y && was.k === cam.k) this.copy(b, g);
    else this.city(g, cam);
    return c;
  }
  copy(from, g) {
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalAlpha = 1;
    g.drawImage(from, 0, 0);
  }
  /** On the way from one place to the next two pictures move and melt into each other. Drawing every street in every frame would be slow. */
  glide(e) {
    const g = this.back,
      { x, y, k } = this.cam,
      d = this.dpr;
    this.seen = null;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalAlpha = 1;
    g.fillStyle = '#000';
    g.fillRect(0, 0, g.canvas.width, g.canvas.height);
    this.trip.pics.forEach((c, i) => {
      const s = k / c.cam.k;
      g.globalAlpha = i ? e : 1;
      g.drawImage(
        c,
        ((this.W / 2) * (1 - s) + (c.cam.x - x) * k) * d,
        ((this.H / 2) * (1 - s) - (c.cam.y - y) * k) * d,
        this.W * s * d,
        this.H * s * d,
      );
    });
    g.globalAlpha = 1;
  }
  city(g = this.back, cam = this.cam) {
    const { k } = cam,
      d = this.dpr;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.fillStyle = '#000';
    g.fillRect(0, 0, g.canvas.width, g.canvas.height);
    g.setTransform(d * k, 0, 0, d * k, d * (this.W / 2 - cam.x * k), d * (this.H / 2 + cam.y * k));
    g.lineJoin = g.lineCap = 'round';
    g.fillStyle = '#0a1724';
    g.fill(this.water, 'evenodd');
    const near = clamp((k - 0.11) / 0.12, 0, 1);
    const thin = clamp((k - 0.025) / 0.05, 0.35, 1);
    if (near > 0 && this.streets.kinds[2]) {
      g.strokeStyle = `rgba(255,255,255,${0.085 * near})`;
      g.lineWidth = 0.8 / k;
      g.stroke(this.streets.kinds[2]);
    }
    g.strokeStyle = `rgba(255,255,255,${0.11 * thin + 0.05 * near})`;
    g.lineWidth = (0.7 + 0.5 * near) / k;
    g.stroke(this.streets.kinds[1]);
    g.strokeStyle = `rgba(255,255,255,${0.23 * (0.45 + 0.55 * thin) + 0.05 * near})`;
    g.lineWidth = (0.8 + 0.4 * thin + 1 * near) / k;
    g.stroke(this.streets.kinds[0]);
  }
  /** A name on the map that stays readable over any line. */
  label(g, text, x, y, o = {}) {
    g.font = `${o.bold ? 600 : 500} ${o.size || 16}px "Schibsted Grotesk", sans-serif`;
    g.textAlign = o.align || 'center';
    g.textBaseline = 'middle';
    const w = g.measureText(text).width / 2;
    if (g.textAlign === 'center') x = clamp(x, w + 10, this.W - w - 10);
    g.lineWidth = 7;
    g.strokeStyle = 'rgba(0,0,0,.88)';
    g.lineJoin = 'round';
    g.strokeText(text, x, y);
    g.fillStyle = o.color || '#fff';
    g.fillText(text, x, y);
  }
  /** The same, on the side of a point where it covers the least. */
  tag(g, text, x, y, r, o = {}) {
    g.font = `${o.bold ? 600 : 500} ${o.size || 16}px "Schibsted Grotesk", sans-serif`;
    const w = g.measureText(text).width,
      d = r + 15;
    let best,
      low = Infinity;
    for (const [i, [cx, cy]] of [
      [x, y - d],
      [x, y + d],
      [x + r + 9 + w / 2, y],
      [x - r - 9 - w / 2, y],
      [x + w / 2, y - d],
      [x - w / 2, y - d],
      [x + w / 2, y + d],
      [x - w / 2, y + d],
    ].entries()) {
      let bad = i * 0.3;
      if (cx - w / 2 < 8 || cx + w / 2 > this.W - 8 || cy < 60) bad += 50;
      for (const q of o.avoid || [])
        if (Math.abs(q[0] - cx) < w / 2 + (q[2] || 5) && Math.abs(q[1] - cy) < 9 + (q[2] || 5)) bad += q[3] || 1;
      if (bad < low) {
        low = bad;
        best = [cx, cy];
      }
    }
    this.label(g, text, best[0], best[1], { ...o, align: 'center' });
    o.avoid?.push(...[-0.4, -0.2, 0, 0.2, 0.4].map(f => [best[0] + f * w, best[1], 9, 4]));
  }
  /** One line above the picture that says what it shows right now: a word in grey, a value in white. */
  caption(g, section, text, value = '', a = 1, y = 0) {
    const q = this.room(section),
      n = this.narrow;
    y ||= q.y + (n ? 10 : 16);
    g.save();
    g.globalAlpha *= a;
    g.textAlign = 'left';
    g.textBaseline = 'alphabetic';
    g.lineJoin = 'round';
    g.strokeStyle = '#000';
    g.lineWidth = 7;
    let size = n ? 15 : 17 * this.f;
    const font = () => {
      g.font = `400 ${size}px "Schibsted Grotesk", sans-serif`;
      return text ? g.measureText(text).width : 0;
    };
    while (value === '' && size > 11 && font() > q.w - 6) size -= 0.5;
    const w = text ? font() + 10 : 0,
      x = q.x + (n ? 4 : 0);
    if (text) {
      g.strokeText(text, x, y);
      g.fillStyle = '#c9c9c6';
      g.fillText(text, x, y);
    }
    g.font = `500 ${n ? 21 : 27 * this.f}px Finlandica, sans-serif`;
    if (value !== '') {
      g.strokeText(value, x + w, y);
      g.fillStyle = '#fff';
      g.fillText(value, x + w, y);
    }
    g.restore();
  }
  /** How long a kilometre is on the screen right now. */
  scale(g, section) {
    if (this.flying) return;
    const q = this.room(section),
      n = this.narrow,
      m = [100, 200, 500, 1000, 2000, 5000].findLast(v => v * this.cam.k < (n ? 84 : 130)) || 100,
      w = m * this.cam.k,
      x = q.x + q.w - (n ? 6 : 4),
      y = q.y + q.h - (n ? 10 : 2);
    g.save();
    g.lineCap = 'butt';
    for (const [c, wide] of [
      ['rgba(0,0,0,.88)', 6],
      ['#93959b', 1.5],
    ]) {
      g.beginPath();
      g.moveTo(x - w, y - 5);
      g.lineTo(x - w, y);
      g.lineTo(x, y);
      g.lineTo(x, y - 5);
      g.strokeStyle = c;
      g.lineWidth = wide;
      g.stroke();
    }
    this.label(g, m < 1000 ? `${m} m` : `${m / 1000} km`, x - w / 2, y - 13, {
      size: n ? 12 : 14 * this.f,
      color: '#c9c9c6',
    });
    g.restore();
  }
  dot(g, x, y, r, c) {
    g.beginPath();
    g.arc(x, y, r, 0, Math.PI * 2);
    g.fillStyle = c;
    g.fill();
  }
  ring(g, x, y, r, c, w = 2.5) {
    g.beginPath();
    g.arc(x, y, r, 0, Math.PI * 2);
    g.strokeStyle = c;
    g.lineWidth = w;
    g.stroke();
  }
}
