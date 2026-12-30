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
  hub: { hub: '', thesis: 'thesis/' },
  norway: { norway: '', oslo: 'oslo/', bergen: 'bergen/', trondheim: 'trondheim/' },
  helsinki: { helsinki: '' },
  tartu: { tartu: '' },
};
const FONTS = [
  ['Finlandica', 'finlandica-latin-wght-normal.woff2', '400 700'],
  ['Schibsted Grotesk', 'schibsted-grotesk-latin-wght-normal.woff2', '400 900'],
];
const TYPE = { '.webp': 'image/webp', '.woff2': 'font/woff2', '.csv': 'text/csv;charset=utf-8' };
const UPDATED = '2026-12-30';
const COUNTER = ''; // the code of a GoatCounter account counts visits, without cookies. Without a code nothing is counted

const file = f => path.join(HERE, f),
  text = f => fs.readFileSync(file(f), 'utf8'),
  json = f => JSON.parse(text(f));
const esc = s => String(s).replaceAll('&', '&amp;').replaceAll('"', '&quot;');
const PHOTOS = json('photos/photos.json'),
  NEXT = json('pages/next.json'); // the last screen of every page: where to go from here

/** What stands behind a drawing, by screen. A note for one page goes before the one for all. */
const NOTES = new Map(
  [...text('pages/notes.html').matchAll(/<!-- (\w+)(?: (\w+))? \| (\S+) -->([^]*?)(?=<!--|$)/g)].map(
    ([, scene, page, code, words]) => [`${scene} ${page ?? ''}`, { code, words: words.trim() }],
  ),
);
const note = (scene, page) => NOTES.get(`${scene} ${page}`) || NOTES.get(`${scene} `);

/** Two explanations of the same screen need a switch. */
const VOICES = `<div class="voice" role="group" aria-label="Explanation"><button type="button" data-voice="plain" aria-pressed="true">In plain words</button><button type="button" data-voice="tech" aria-pressed="false">Technical</button></div>`;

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

/** The page and its tables as search engines read them. */
function about(name, meta, canonical) {
  const by = { '@type': 'Person', name: 'Melih Arık', url: 'https://meliharik.dev/' },
    tables = fs.readdirSync(file(`data/${name}`)).filter(f => f !== 'find.csv');
  return {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'Article',
        headline: '{{title}}',
        description: '{{description}}',
        author: by,
        dateModified: UPDATED,
        image: `${canonical}cover.jpg`,
        mainEntityOfPage: canonical,
        inLanguage: 'en',
      },
      {
        '@type': 'Dataset',
        name: meta.dataset,
        description: `The tables behind the page {{title}}. ${meta.credits}`,
        url: canonical,
        creator: by,
        license: meta.licence[1],
        isAccessibleForFree: true,
        temporalCoverage: meta.period,
        spatialCoverage: meta.place,
        distribution: tables.map(f => ({
          '@type': 'DataDownload',
          name: f,
          encodingFormat: 'text/csv',
          contentUrl: `${canonical}data/${f}`,
        })),
      },
    ],
  };
}

/** One page. `url` says where a file is found from this page, `canonical` is its public address. */
function render(name, { url, style, code, canonical, where }) {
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
  const others = NEXT.cities.filter(c => c.page !== name),
    shown = new Set([...meta.photos, ...others.map(c => c.photo)]);
  for (const p of [...shown].map(k => PHOTOS[k])) {
    const k = p.by + p.lic,
      q = people.get(k) || { ...p, urls: [] };
    if (!q.urls.includes(p.url)) q.urls.push(p.url);
    people.set(k, q);
  }
  const credit = [...people.values()]
    .map(
      p =>
        `${p.urls.map((u, i) => `<a href="${u}" target="_blank" rel="noopener">${i ? i + 1 : p.by}</a>`).join(' ')}, <a href="${p.licurl}" target="_blank" rel="noopener">${p.lic.replace(' licence', '')}</a>`,
    )
    .join('; ');
  const [year] = UPDATED.split('-');
  const fixed = {
    ...meta,
    updated: `${new Date(UPDATED).toLocaleString('en', { month: 'long' })} ${year}`,
    which: others.length < NEXT.cities.length ? 'other cities' : 'cities',
    tables: `https://github.com/${meta.repo}/tree/main/docs/${where ?? ''}data`,
    credits: `${meta.credits} Photos, cropped and darkened: ${credit}.${COUNTER && ' Visits are counted with GoatCounter, without cookies and without names.'}`,
  };

  /** Names in double braces become numbers. A name that does not exist stops everything. */
  const fill = s =>
    s
      .replace(
        /\{\{by:(\w+)\}\}/g,
        (_, k) =>
          `Photo by <a href="${PHOTOS[k].url}" target="_blank" rel="noopener">${PHOTOS[k].by}</a>, ${PHOTOS[k].lic}`,
      )
      .replace(/\{\{(\w+)\.(\w+)\}\}/g, (_, page, k) => {
        const v = json(`data/${page}.facts.json`)[k]; // a number of another page
        if (v === undefined) throw new Error(`${name}: ${page} has no number called ${k}`);
        return v;
      })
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
    .filter(k => !meta.doors?.some(d => d.photo === k))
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
<meta name="author" content="Melih Arık">
<script type="application/ld+json">${JSON.stringify(about(name, meta, canonical)).replaceAll('</', '<\\/')}</script>
${FONTS.map(([, f]) => `<link rel="preload" href="${url('fonts/' + f)}" as="font" type="font/woff2" crossorigin>`).join('\n')}`;

  // every drawing gets a link to its table, which opens the note that explains it
  const has = f => fs.existsSync(file(`data/${name}/${f}.csv`)),
    noted = [];
  const main = words.replace(/<section id="(\w+)"[^]*?<\/section>/g, (section, id) => {
    if (section.includes('<p class="tech">')) section = section.replace('<p class="plain">', `${VOICES}$&`);
    if (/^<section[^>]*(data-(photo|doors)|tall)/.test(section)) return section;
    if (!note(id, name) || !has(id)) throw new Error(`${name}: ${id} has no ${has(id) ? 'note' : 'table'}`);
    noted.push(id);
    const link = `<p class="how-line"><a class="how" href="${url(`data/${name}/${id}.csv`)}" download="${name} ${id}.csv">Data and method</a></p>`,
      end = section.search(/\n {4}<\/div>(\n {4}<div class="clock|\n {4}<p class="credit|\n {2}<\/section>)/);
    if (end < 0) throw new Error(`${name}: ${id} has no panel`);
    return `${section.slice(0, end)}\n      ${link}${section.slice(end)}`;
  });
  const notes = noted
    .map(id => {
      const { code, words } = note(id, name),
        at = code.startsWith('https:') ? code : `https://github.com/meliharik/nordic-bikes/blob/main/${code}`;
      return `<template id="n-${id}"><h2></h2>${words}<h3>The numbers</h3><p class="row"><a class="alt csv" download="${name} ${id}.csv">Download the table</a><a class="alt" href="${at}" target="_blank" rel="noopener">See the code</a></p><div class="table" tabindex="0" role="region" aria-label="Table"></div></template>`;
    })
    .join('\n');

  // the other cities, each with a photo and one thing worth a look
  const cards = others.map(
      c =>
        `<a class="card" href="${c.href}"><img src="${url(`photos/${c.photo}-c.webp`)}" alt="${esc(PHOTOS[c.photo].alt)}" width="720" height="${Math.round((720 * PHOTOS[c.photo].h) / PHOTOS[c.photo].w)}" loading="lazy" decoding="async" style="object-position:${c.at}"><strong>${c.name}</strong><span>${c.line}</span></a>`,
    ),
    also = NEXT.also
      .filter(c => c.page !== name && (!c.only || c.only.includes(name)))
      .map(c => `<a href="${c.href}"><strong>${c.name}</strong><span>${c.line}</span></a>`);

  const counter =
    COUNTER && !one
      ? `\n<script data-goatcounter="https://${COUNTER}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>`
      : '';
  const parts = {
    cards: fill(cards.join('')),
    also: fill(also.join('')),
    main: fill(main),
    notes: fill(notes),
    meta: fill(head),
    photos,
    doors: doors ? fill(doors) : '',
    style,
    script: `<script type="application/json" id="data">${JSON.stringify(data).replaceAll('</', '<\\/')}</script>\n${code}${counter}`,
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
    fs.rmSync(path.join(dir, 'data'), { recursive: true, force: true });
    fs.cpSync(file(`data/${page}`), path.join(dir, 'data'), { recursive: true });
    fs.writeFileSync(
      path.join(dir, 'index.html'),
      render(page, {
        url: f => (f.startsWith('data/') ? `data/${path.basename(f)}` : base + copy(f)),
        where: folder,
        style: `<link rel="stylesheet" href="${base}${css}">`,
        code: `<script type="module" src="${base}${js}"></script>`,
        canonical: `${WEB}${repo}/${folder}`,
      }),
    );
  }
  for (const f of fs.readdirSync(file('fonts')).filter(f => f.endsWith('.txt')))
    fs.copyFileSync(file('fonts/' + f), path.join(files, f));
  fs.writeFileSync(path.join(where, '.nojekyll'), '');
  fs.writeFileSync(
    path.join(where, 'sitemap.xml'),
    `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${Object.values(SITES[name])
  .map(folder => `  <url><loc>${WEB}${repo}/${folder}</loc><lastmod>${UPDATED}</lastmod></url>`)
  .join('\n')}
</urlset>
`,
  );
} else {
  console.error(
    `node build.mjs <${Object.keys(SITES).join('|')}> <docs folder>\nnode build.mjs <page> --one <file.html>`,
  );
  process.exit(1);
}
