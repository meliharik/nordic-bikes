/* The pages, from their words, their numbers, their data and their photos.

   node build.mjs norway ../../norway-bike-analysis/docs    a whole site, ready for GitHub Pages
   node build.mjs tartu --one tartu.html                    a single page in a single file that opens anywhere */
import { build } from 'esbuild';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

const HERE = import.meta.dirname,
  WEB = 'https://meliharik.github.io/';
const SITES = {
  // which pages belong to a site, and the folder of each
  hub: { hub: '' },
  norway: { norway: '', oslo: 'oslo/', bergen: 'bergen/', trondheim: 'trondheim/' },
  helsinki: { helsinki: '' },
  tartu: { tartu: '' },
};
const FONTS = [
  ['Finlandica', 'finlandica-latin-wght-normal.woff2', '400 700'],
  ['Schibsted Grotesk', 'schibsted-grotesk-latin-wght-normal.woff2', '400 900'],
];
const TYPE = { '.webp': 'image/webp', '.woff2': 'font/woff2' };

const file = f => path.join(HERE, f),
  text = f => fs.readFileSync(file(f), 'utf8'),
  json = f => JSON.parse(text(f));
const esc = s => String(s).replaceAll('&', '&amp;').replaceAll('"', '&quot;');
const PHOTOS = json('photos/photos.json');

/** Every scene there is. A screen without a photo needs one with its name. */
const SCENES = new Set(
  fs
    .readdirSync(file('src/scenes'))
    .flatMap(f => [...text('src/scenes/' + f).matchAll(/export (?:function|const) (\w+)/g)].map(m => m[1])),
);

const script = (
  await build({
    entryPoints: [file('src/app.js')],
    bundle: true,
    minify: true,
    format: 'esm',
    target: 'es2022',
    write: false,
  })
).outputFiles[0].text;

/** Settings from the extra part of a page replace or complete those of its data. */
function merge(a, b = {}) {
  for (const [k, v] of Object.entries(b))
    a[k] = v && typeof v === 'object' && !Array.isArray(v) && a[k] ? merge(a[k], v) : v;
  return a;
}

/** One page. `url` says where a file is found from this page, `canonical` is its public address. */
function render(name, { url, style, code, canonical }) {
  const page = text(`pages/${name}.html`),
    end = page.indexOf('-->'),
    meta = JSON.parse(page.slice(4, end)),
    words = page.slice(end + 3);
  const facts = json(`data/${name}.facts.json`),
    data = merge(json(`data/${name}.json`), meta.extra),
    unused = new Set(Object.keys(facts)),
    one = !canonical;

  for (const [tag, id] of words.matchAll(/<section id="(\w+)"[^>]*>/g))
    if (!/data-(photo|doors)/.test(tag) && !SCENES.has(id === 'calm' ? 'calmer' : id))
      throw new Error(`${name}: no scene for ${id}`);
  data.photos = Object.fromEntries(
    meta.photos.map(k => {
      const { w, h, box, phone, focus } = PHOTOS[k];
      return [k, { w, h, box, phone, focus }];
    }),
  );

  // who took the photos. two photos of one person share a name
  const people = new Map();
  for (const p of meta.photos.map(k => PHOTOS[k])) {
    const k = p.by + p.lic,
      q = people.get(k) || { ...p, urls: [] };
    if (!q.urls.includes(p.url)) q.urls.push(p.url);
    people.set(k, q);
  }
  const credit = [...people.values()]
    .map(
      p =>
        `${p.urls.map((u, i) => `<a href="${u}" target="_blank" rel="noopener">${i ? i + 1 : p.by}</a>`).join(' ')}, <a href="${p.licurl}" target="_blank" rel="noopener">${p.lic}</a>`,
    )
    .join('; ');
  const fixed = {
    ...meta,
    credits: `${meta.credits} Photos, cropped and darkened: ${credit}.`,
    more: meta.more.map(([u, t]) => `<a href="${u}">${t}</a>`).join(''),
  };

  /** Names in double braces become numbers. A name that does not exist stops everything. */
  const fill = s =>
    s
      .replace(
        /\{\{by:(\w+)\}\}/g,
        (_, k) =>
          `Photo by <a href="${PHOTOS[k].url}" target="_blank" rel="noopener">${PHOTOS[k].by}</a>, ${PHOTOS[k].lic}`,
      )
      .replace(/\{\{(\w+)\}\}/g, (_, k) => {
        if (typeof fixed[k] === 'string') return fill(fixed[k]);
        if (!(k in facts)) throw new Error(`${name}: no number called ${k}`);
        unused.delete(k);
        return facts[k];
      });

  const both = (k, sizes) => {
    const big = url(`photos/${k}.webp`);
    return one
      ? `src="${big}"`
      : `src="${big}" srcset="${url(`photos/${k}-s.webp`)} 1100w, ${big} ${PHOTOS[k].w}w" sizes="${sizes}"`;
  };
  const photos = meta.photos
    .filter(k => !meta.doors || k === meta.starphoto)
    .map(
      (k, i) =>
        `<img data-id="${k}" alt="${esc(PHOTOS[k].alt)}" width="${PHOTOS[k].w}" height="${PHOTOS[k].h}" ${both(k, '(max-width: 860px) 190vw, 130vw')} fetchpriority="${i || meta.doors ? 'low' : 'high'}" decoding="async">`,
    )
    .join('');
  const doors =
    meta.doors &&
    `<nav id="doors" aria-label="Cities">${meta.doors.map(d => `<a href="${d.href}" data-photo="${d.photo}" style="--x:${d.x}%;--y:${d.y}%"><img ${both(d.photo, '(max-width: 860px) 100vw, 60vw')} alt="${esc(PHOTOS[d.photo].alt)}"><div><strong>${d.name}</strong><span>${d.line}</span></div></a>`).join('')}</nav>`;
  const head = one
    ? ''
    : `<link rel="canonical" href="${canonical}">
<meta property="og:type" content="website">
<meta property="og:url" content="${canonical}">
<meta property="og:title" content="{{title}}">
<meta property="og:description" content="{{description}}">
<meta property="og:image" content="${canonical}cover.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
${FONTS.map(([, f]) => `<link rel="preload" href="${url('fonts/' + f)}" as="font" type="font/woff2" crossorigin>`).join('\n')}`;

  const parts = {
    main: fill(words),
    meta: fill(head),
    photos,
    doors: doors ? fill(doors) : '',
    style,
    script: `<script type="application/json" id="data">${JSON.stringify(data).replaceAll('</', '<\\/')}</script>\n${code}`,
  };
  const html = fill(text('src/shell.html')).replace(/<!--(\w+)-->/g, (_, k) => parts[k]);
  console.log(`${name}: ${Math.round(html.length / 1000)} kB, ${Object.keys(facts).length - unused.size} numbers`);
  return html;
}

const faces = src =>
  FONTS.map(
    ([name, f, weight]) =>
      `@font-face{font-family:"${name}";src:url(${src('fonts/' + f)}) format("woff2");font-weight:${weight};font-display:swap}`,
  ).join('');
const [name, where, out] = process.argv.slice(2);

if (where === '--one') {
  const url = f => `data:${TYPE[path.extname(f)]};base64,${fs.readFileSync(file(f)).toString('base64')}`;
  fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
  fs.writeFileSync(
    out,
    render(name, {
      url,
      style: `<style>${faces(url)}${text('src/style.css')}</style>`,
      code: `<script type="module">${script}</script>`,
    }),
  );
} else if (SITES[name] && where) {
  const files = path.join(where, 'files'),
    repo = JSON.parse(text(`pages/${name}.html`).slice(4, text(`pages/${name}.html`).indexOf('-->'))).repo.split(
      '/',
    )[1];
  fs.rmSync(files, { recursive: true, force: true });
  fs.mkdirSync(files, { recursive: true });
  /** Every file carries a mark of its content in its name, so a browser never mixes two versions. */
  const put = (f, body) => {
    const e = path.extname(f),
      n = `${path.basename(f, e)}.${createHash('sha1').update(body).digest('hex').slice(0, 8)}${e}`;
    fs.writeFileSync(path.join(files, n), body);
    return n;
  };
  const copy = f => put(f, fs.readFileSync(file(f)));
  const css = put('page.css', faces(copy) + text('src/style.css')),
    js = put('page.js', script);
  for (const [page, folder] of Object.entries(SITES[name])) {
    const base = folder ? '../files/' : 'files/',
      dir = path.join(where, folder);
    fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(
      path.join(dir, 'index.html'),
      render(page, {
        url: f => base + copy(f),
        style: `<link rel="stylesheet" href="${base}${css}">`,
        code: `<script type="module" src="${base}${js}"></script>`,
        canonical: `${WEB}${repo}/${folder}`,
      }),
    );
  }
  for (const f of fs.readdirSync(file('fonts')).filter(f => f.endsWith('.txt')))
    fs.copyFileSync(file('fonts/' + f), path.join(files, f));
  fs.writeFileSync(path.join(where, '.nojekyll'), '');
} else {
  console.error(
    `node build.mjs <${Object.keys(SITES).join('|')}> <docs folder>\nnode build.mjs <page> --one <file.html>`,
  );
  process.exit(1);
}
