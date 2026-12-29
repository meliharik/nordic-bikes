import { $, calm, clamp } from './lib.js';

/** Real photos behind the text. On a wide screen a photo fills everything beside the text, on a phone the part above it. */
export class Photos {
  constructor(S, list) {
    this.S = S;
    this.all = {};
    this.now = null;
    for (const [id, p] of Object.entries(list)) {
      const el = document.querySelector(`#photos [data-id="${id}"]`);
      if (el) this.all[id] = { ...p, id, el };
    }
  }
  /** The part of the window for the photo of a section. */
  room(section) {
    const { S } = this,
      panel = $('.panel', section);
    if (S.narrow) return { x: 0, y: 0, w: S.W, h: Math.max(200, panel.offsetTop + 40) };
    const x = panel.offsetLeft + panel.offsetWidth * 0.5;
    return { x, y: 0, w: S.W - x, h: S.H };
  }
  /** Puts a photo there, as large as needed, with its bike as near to the middle as the edges allow. */
  place(id, section) {
    const { S } = this,
      p = this.all[id],
      r = this.room(section),
      [a, b, c, d] = S.narrow ? p.phone : p.box,
      k = Math.max(r.w / p.w, r.h / p.h, Math.min(r.w / ((c - a) * p.w), r.h / ((d - b) * p.h)) * 0.9),
      w = p.w * k,
      h = p.h * k,
      mid = S.narrow ? 0.5 : 0.54, // a little to the right, because the left side fades into the text
      x = clamp(r.x + r.w * mid - ((a + c) / 2) * w, r.x + r.w - w, r.x),
      y = clamp(r.y + r.h / 2 - ((b + d) / 2) * h, r.y + r.h - h, r.y);
    p.at = { x, y, w, h };
    Object.assign(p.el.style, {
      left: `${x}px`,
      top: `${y}px`,
      width: `${w}px`,
      height: `${h}px`,
      transformOrigin: `${p.focus[0] * 100}% ${p.focus[1] * 100}%`,
    });
    this.shade(r);
  }
  /** The dark behind the text begins where the photo ends. */
  shade(r) {
    const s = $('#photos .shade').style;
    s.setProperty('--from', `${this.S.narrow ? this.S.H - r.h : r.x}px`);
  }
  /** One photo to the front, the others away. */
  on(id, section, slow) {
    this.place(id, section);
    this.now = this.all[id];
    for (const p of Object.values(this.all)) {
      p.el.style.transition = slow && !calm ? 'opacity 1.1s' : 'none';
      p.el.style.opacity = p === this.now ? 1 : 0;
      p.el.style.transform = '';
    }
  }
  off() {
    this.now = null;
    for (const p of Object.values(this.all)) {
      p.el.style.transition = calm ? 'none' : 'opacity .8s';
      p.el.style.opacity = 0;
    }
  }
  loaded(scene) {
    const list = scene.strips ? [...document.querySelectorAll('#doors img')] : [this.all[scene.photo].el];
    return list.every(q => q.complete && q.naturalWidth);
  }
  /** Everything the photo screen shows, painted into a canvas: the photo, the dark beside it, or the doors of a first screen. */
  still(scene, c, dpr) {
    const { S } = this,
      g = c.getContext('2d');
    c.width = Math.round(S.W * dpr);
    c.height = Math.round(S.H * dpr);
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = '#000';
    g.fillRect(0, 0, S.W, S.H);
    if (scene.strips) return scene.strips(g);
    const p = this.all[scene.photo];
    this.place(scene.photo, scene.el);
    const r = this.room(scene.el),
      { x, y, w, h } = p.at;
    g.drawImage(p.el, x, y, w, h);
    const dark = g => {
      const s = S.narrow ? g.createLinearGradient(0, r.h, 0, r.h - 110) : g.createLinearGradient(r.x, 0, r.x + 460, 0);
      for (const [t, a] of FADE) s.addColorStop(t, `rgba(0,0,0,${a})`);
      g.fillStyle = s;
      if (S.narrow) g.fillRect(0, r.h - 110, S.W, S.H);
      else g.fillRect(0, 0, r.x + 460, S.H);
    };
    dark(g);
    const area = S.narrow ? { x: 0, y: 0, w: S.W, h: r.h - 20 } : { x: r.x + 60, y: 0, w: S.W - r.x - 60, h: S.H };
    return { area, focus: { x: x + p.focus[0] * w, y: y + p.focus[1] * h }, strips: null, dark };
  }
}
/** How the dark beside a photo ends, the same steps as in the style sheet. */
const FADE = [
  [0, 1],
  [0.2, 0.93],
  [0.45, 0.62],
  [0.72, 0.22],
  [1, 0],
];

/** A screen with a photo. The words are in the page, there is nothing to draw. */
export const picture = el => ({ a: 0, photo: el.dataset.photo, way: el.dataset.way, el, draw: () => false });

/** The first screen of a page about several cities: one photo for each, as a link. */
export const doors = (S, D, el) => {
  const box = $('#doors'),
    list = [...box.children].map(a => ({ a, img: $('img', a), p: D.photos[a.dataset.photo] }));
  const place = () => {
    const p = $('.panel', el);
    box.style.setProperty('--top', p.offsetTop + p.offsetHeight + (S.narrow ? 16 : 34) + 'px');
  };
  return {
    a: 0,
    photo: 'doors',
    way: el.dataset.way,
    el,
    draw: () => false,
    resize: place,
    enter: place,
    strips(g) {
      const strips = list.map(({ a, img, p }) => {
        const r = a.getBoundingClientRect(),
          k = Math.max(r.width / p.w, r.height / p.h),
          [u, v] = getComputedStyle(img)
            .objectPosition.split(' ')
            .map(q => parseFloat(q) / 100),
          low = g.createLinearGradient(0, r.top + r.height * 0.4, 0, r.bottom);
        g.drawImage(
          img,
          ((p.w - r.width / k) * u * img.naturalWidth) / p.w,
          ((p.h - r.height / k) * v * img.naturalHeight) / p.h,
          ((r.width / k) * img.naturalWidth) / p.w,
          ((r.height / k) * img.naturalHeight) / p.h,
          r.left,
          r.top,
          r.width,
          r.height,
        );
        g.fillStyle = 'rgba(0,0,0,.08)';
        g.fillRect(r.left, r.top, r.width, r.height);
        low.addColorStop(0, 'rgba(0,0,0,0)');
        low.addColorStop(1, 'rgba(0,0,0,.9)');
        g.fillStyle = low;
        g.fillRect(r.left, r.top + r.height * 0.4, r.width, r.height * 0.6);
        return { x: r.left, y: r.top, w: r.width, h: r.height };
      });
      const top = strips[0].y;
      return {
        strips,
        area: { x: 0, y: top, w: S.W, h: S.H - top },
        focus: { x: S.W / 2, y: top + (S.H - top) / 2 },
      };
    },
  };
};
