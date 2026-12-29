import { $, h, s, load, whenNear, num, pct, signed, clock, lines, borrowing, barRows, dotRows, partRows, week, pick, legend, tip, untip, stationMap, decode, place, Exposure, chrome, settle, COLOR, NAME, INK, esc } from './site.js?v=3c74dc36';

const D = await load('page.json'), C = D.five, F = D.forecast, FIVE = ['oslo', 'bergen', 'trondheim', 'helsinki', 'tartu'], FOUR = FIVE.filter(k => C[k].temp), HAVE = FIVE.filter(k => F[k]);
chrome();
const water = Object.fromEntries(FIVE.map(k => [k, load(`water_${k}.json`)]));
const keys = ks => ks.map(k => ({ name: NAME[k], color: COLOR[k] })), by = (ks, f) => ks.map(k => ({ name: NAME[k], color: COLOR[k], ...f(C[k], k) }));

// ---------- hero: five days side by side, all at the same hour
{
  const BOX = { trondheim: [.044, .12, .16, .28], bergen: [.215, .15, .17, .4], oslo: [.385, .1, .235, .58], helsinki: [.645, .09, .335, .42], tartu: [.765, .56, .165, .27] };
  const SMALL = { oslo: [0, .02, .5, .5], helsinki: [.46, 0, .54, .42], bergen: [0, .56, .33, .42], trondheim: [.35, .56, .29, .36], tartu: [.66, .5, .34, .42] };
  const order = ['oslo', 'bergen', 'trondheim', 'helsinki', 'tartu'], labels = order.map(k => h('span', { class: 'lab', style: `--c:${COLOR[k]}` }, h('i'), NAME[k]));
  $('.hero').append(...labels);
  const layout = (w, H) => order.map((k, i) => {
    const wide = w > 900, [x, y, a, b] = (wide ? BOX : SMALL)[k], top = wide ? 40 : 70, high = wide ? H - 60 : H * .5, q = wide ? { x: x * w, y: top + y * high, w: a * w, h: b * high } : { x: 14 + x * (w - 28), y: top + y * high, w: a * (w - 28), h: b * high };
    labels[i].style.cssText += `;left:${q.x}px;top:${q.y + (wide ? -14 : -18) - (wide && k === 'bergen' ? 24 : 0)}px`;
    return q;
  });
  const hero = new Exposure($('.hero'), { seconds: 90, layout }), START = 4;
  const days = await Promise.all(order.map(k => load(`day_${k}.json`))), sea = await Promise.all(order.map(k => water[k]));
  hero.show(days.map((d, i) => {
    const late = +d.start.slice(11, 13) - START, trips = d.trips.slice();
    for (let j = 0; j < trips.length; j += 5) trips[j] += late * 3600;
    return { day: { ...d, trips, start: d.start.slice(0, 10) + ' 04:00', hours: d.hours + late }, water: sea[i], color: order[i] === 'tartu' ? '#cfd3d8' : COLOR[order[i]], marks: [], open: 9, fade: { oslo: .042, bergen: .034, trondheim: .045, helsinki: .04, tartu: .05 }[order[i]], glow: .26 };
  }));
  $('.hero .where').textContent = 'Five real days, all drawn at the same hour. In Tartu the lines are GPS tracks.';
}

// ---------- what is the same
lines($('#temp'), { series: by(FOUR, c => ({ x: c.temp.x, y: c.temp.mid, lo: c.temp.lo, hi: c.temp.hi })), x: { dom: [-8, 26], ticks: [-5, 0, 5, 10, 15, 20, 25], fmt: v => (v < 0 ? '\u2212' : '') + Math.abs(v) + '°', tip: v => `${num(v, 1)} °C` }, y: { dom: [-80, 40], ticks: [-80, -60, -40, -20, 0, 20, 40], fmt: v => pct(v) } });
dotRows($('#rain'), Object.keys(C.oslo.rain).map(k => ({ name: k[0].toUpperCase() + k.slice(1).replace(/(\d+) to (\d+)/, (_, a, b) => `${a} to ${b}`), vs: FOUR.map(c => C[c].rain[k]) })), { keys: keys(FOUR), min: -60, max: 0, ticks: [-60, -40, -20, 0], fmt: v => pct(v), name: '38%' });

// ---------- lanes and main roads
const range = q => ({ v: q[0], lo: q[1], hi: q[2] });
barRows($('#lane'), by(FIVE, c => range(c.lane)), { min: 0, max: 140, fmt: v => pct(v), name: '24%' });
barRows($('#mainroad'), by(FIVE, c => range(c.main)), { min: -95, max: 40, fmt: v => pct(v), name: '24%' });

// ---------- what differs
for (const k of FIVE) {
  const box = h('div');
  $('#weeks').append(h('div', {}, h('h3', { style: 'margin-bottom:10px' }, NAME[k]), box));
  week(box, C[k].week, COLOR[k]);
}
lines($('#pull'), { series: by(FIVE, c => ({ x: c.pull.map(q => q[0]), y: c.pull.map(q => q[1]) })), direct: false, x: { dom: [0, 5], ticks: [0, 1, 2, 3, 4, 5], fmt: v => v + ' km', tip: v => num(v, 1) + ' km' }, y: { dom: [0, 100], ticks: [0, 25, 50, 75, 100], fmt: num } });
barRows($('#hill'), by(FIVE, c => range(c.hill)), { min: -10, max: 1, fmt: v => signed(v, 1) || '0', name: '24%' });

// ---------- the two graphs
whenNear($('#graph'), () => {
  let city = 'tartu', mode = 'stands', pickS = {}, pickR = {}, redraw = () => {};
  const info = $('#graphinfo'), note = $('#graphnote');
  const geo = g => { const o = new Float32Array(g.length); let a = 0, b = 0; for (let i = 0; i < g.length; i += 2) { a += g[i]; b += g[i + 1]; o[i] = a / 1e5; o[i + 1] = b / 1e5; } return o; };
  const start = async () => {
    const k = city, [G, w] = await Promise.all([load(`graphs_${k}.json`), water[k]]);
    if (k !== city) return;
    const st = G.stations.map(q => ({ name: q[0], lat: q[1], lon: q[2] })), c = [st.reduce((a, q) => a + q.lat, 0) / st.length, st.reduce((a, q) => a + q.lon, 0) / st.length];
    const load_ = new Array(st.length).fill(0); for (const r of G.routes) { load_[r[0]] += r[2]; load_[r[1]] += r[2]; }
    pickS[k] ??= load_.indexOf(Math.max(...load_)); pickR[k] ??= 0;
    const P = place(D.centers[k]), at = st.map(q => P(q.lat, q.lon)), near = i => at.map((q, j) => [j, Math.hypot(q[0] - at[i][0], q[1] - at[i][1])]).filter(q => q[0] !== i && q[1] < 500).sort((a, b) => a[1] - b[1]).slice(0, 5).map(q => q[0]);
    const paths = G.routes.map(r => geo(r[7]));
    redraw = stationMap($('#graph'), { center: D.centers[k], stations: st, water: w, h: v => Math.max(340, Math.min(640, v * .7)), aria: `The ${mode === 'stands' ? 'graph of stands' : 'graph of routes'} in ${NAME[k]}`, paint: a => {
      a.under.replaceChildren(); a.dots.replaceChildren(); a.over.replaceChildren();
      const line = i => { let d = ''; const p = paths[i]; for (let j = 0; j < p.length; j += 2) { const [x, y] = P(p[j], p[j + 1]); d += (j ? 'L' : 'M') + a.f.x(x).toFixed(1) + ' ' + a.f.y(y).toFixed(1); } return d; };
      const link = (i, j, o) => { const [x0, y0] = a.xy(i), [x1, y1] = a.xy(j), mx = (x0 + x1) / 2 - (y1 - y0) * .1, my = (y0 + y1) / 2 + (x1 - x0) * .1; return s('path', { d: `M${x0} ${y0}Q${mx} ${my} ${x1} ${y1}`, fill: 'none', ...o }); };
      if (mode === 'stands') {
        const i = pickS[k];
        G.out.forEach((q, a0) => q.slice(0, 3).forEach(b0 => a.under.append(link(a0, b0, { stroke: '#2e2e2c', 'stroke-width': 1 }))));
        for (const j of near(i)) a.over.append(link(i, j, { stroke: '#a6a6a3', 'stroke-width': 2, 'stroke-dasharray': '1 5', 'stroke-linecap': 'round' }));
        for (const j of G.alike[i]) a.over.append(link(i, j, { stroke: '#a6a6a3', 'stroke-width': 1.7, 'stroke-dasharray': '7 5' }));
        for (const j of G.out[i]) a.over.append(link(i, j, { stroke: COLOR[k], 'stroke-width': 3.4 }));
        const linked = new Set([...G.out[i], ...G.alike[i], ...near(i)]);
        st.forEach((q, j) => { const [x, y] = a.xy(j), hit = s('circle', { cx: x, cy: y, r: 9, fill: 'transparent' }); hit.onclick = () => { pickS[k] = j; redraw(); }; hit.onpointermove = e => tip(`<b>${esc(q.name)}</b><br>Click to see its links`, e.clientX, e.clientY); hit.onpointerleave = untip; a.dots.append(s('circle', { cx: x, cy: y, r: linked.has(j) ? 4.6 : 2.6, fill: linked.has(j) ? INK : '#7d7d7a' }), hit); });
        const [x, y] = a.xy(i); a.over.append(s('circle', { cx: x, cy: y, r: 7.5, fill: COLOR[k], stroke: '#000', 'stroke-width': 2 }));
        const row = (t, js) => js.length ? h('tr', {}, h('td', {}, t), h('td', {}, js.map(j => st[j].name.trim()).join(', '))) : null;
        info.replaceChildren(h('h3', { style: 'margin:30px 0 8px' }, st[i].name.trim()), h('table', {}, h('tbody', {}, row('Sends most bikes to', G.out[i]), row('Same rhythm as', G.alike[i]), row('Within 500 metres', near(i)))));
      } else {
        const i = pickR[k], r = G.routes[i], nb = G.route_near[i];
        G.routes.forEach((q, j) => { const d = line(j); a.under.append(s('path', { d, fill: 'none', stroke: '#3b3b39', 'stroke-width': 1.3 })); const hit = s('path', { d, fill: 'none', stroke: 'transparent', 'stroke-width': 9, style: 'cursor:pointer' }); hit.onclick = () => { pickR[k] = j; redraw(); }; hit.onpointermove = e => tip(`<b>${esc(st[q[0]].name)} to ${esc(st[q[1]].name)}</b><br>Click to see its links`, e.clientX, e.clientY); hit.onpointerleave = untip; a.dots.append(hit); });
        for (const j of nb) a.over.append(s('path', { d: line(j), fill: 'none', stroke: '#c4c4c1', 'stroke-width': 2, 'stroke-dasharray': '7 5' }));
        a.over.append(s('path', { d: line(i), fill: 'none', stroke: COLOR[k], 'stroke-width': 4.5, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
        for (const [e, o] of [[r[0], INK], [r[1], COLOR[k]]]) { const [x, y] = a.xy(e); a.over.append(s('circle', { cx: x, cy: y, r: 6.5, fill: o, stroke: '#000', 'stroke-width': 2 })); }
        const row = (t, v) => h('tr', {}, h('td', {}, t), h('td', { class: 'n' }, v));
        info.replaceChildren(h('h3', { style: 'margin:30px 0 8px' }, `${st[r[0]].name.trim()} to ${st[r[1]].name.trim()}`), h('table', {}, h('tbody', {}, row('Length', num(r[3], 1) + ' km'), row('Climb', num(r[6]) + ' m'), row('On cycling infrastructure', num(r[4] * 100) + '%'), row('Traffic stress, 0 to 4', num(r[5], 1)), row('Routes linked to it', num(nb.length)))));
      }
    } });
    const lg = mode === 'stands' ? [['Trades many bikes', COLOR[k]], ['Same rhythm', '#a6a6a3', 'dash'], ['Close by', '#a6a6a3', 'dots']] : [['This route', COLOR[k]], ['Shares its streets', '#c4c4c1', 'dash']];
    $('#graph').parentElement.querySelector('.legend')?.remove(); legend($('#graph'), lg);
    note.textContent = mode === 'stands' ? `${st.length} stands. Click one to see who it listens to.` : `The ${G.routes.length} busiest routes, ${num(G.coverage * 100)}% of all rides. Click one to see which routes it listens to.`;
  };
  pick($('#graphmode'), [{ name: 'Graph of stands', m: 'stands' }, { name: 'Graph of routes', m: 'routes' }], it => { mode = it.m; start(); });
  pick($('#graphcity'), FIVE.map(k => ({ name: NAME[k], color: COLOR[k], k })), it => { city = it.k; start(); }, FIVE.indexOf('tartu'));
});

// ---------- results
if ($('#ladder')) {
  const R = [['same hour last week', 'Same hour last week'], ['usual level', 'What the stand usually does'], ['boosted trees', 'Boosted trees'], ['network, no graph', 'Network, no graph'], ['station graph', 'Graph of stands'], ['station and route graph', 'Both graphs']];
  dotRows($('#ladder'), [...R.map(([m, n]) => ({ name: n, vs: HAVE.map(k => Math.max(0, F[k].models[m].r2)) })), { name: 'Ceiling', note: 'the rest is luck', vs: HAVE.map(k => F[k].ceiling) }], { keys: keys(HAVE), min: 0, max: 90, ticks: [0, 20, 40, 60, 80], fmt: v => num(v, v % 1 ? 1 : 0) + '%', name: '38%' });
  for (const [g, t] of [['first', 'The graph of stands'], ['second', 'The graph of routes on top'], ['streets', 'Street details on the routes']]) {
    const box = h('div'); $('#gains').append(h('div', {}, h('h3', { style: 'margin-bottom:10px' }, t), box));
    barRows(box, HAVE.map(k => ({ name: NAME[k], color: COLOR[k], v: F[k].gain[g][0], lo: F[k].gain[g][1], hi: F[k].gain[g][2] })), { min: D.gain_axis[0], max: D.gain_axis[1], fmt: v => pct(v, 1), name: '30%', val: '58px' });
  }
  barRows($('#hidden'), HAVE.map(k => ({ name: NAME[k], color: COLOR[k], ...range(F[k].gain.streets) })), { min: -2, max: 5, fmt: v => pct(v, 1), name: '24%' });
  barRows($('#unseen'), by(FIVE, c => ({ ...range(c.streets_add), note: `${c.newcomers} stands` })), { min: -5, max: 5.5, fmt: v => signed(v, 1) || '0', name: '24%' });
  barRows($('#rainlane'), by(FIVE.filter(k => C[k].rain_lane), c => range(c.rain_lane)), { min: -5, max: 9, fmt: v => pct(v, 1), name: '24%' });
}

// ---------- three attempts to break the result, and what is left
if ($('#planted')) {
  const q = D.doubts.planted;
  barRows($('#planted'), [['Usual level', q.habit, '#8f8f8c'], ['Network, streets hidden', q.blind, INK], ['Network, streets shown', q.seeing, COLOR.bergen]].map(([name, v, color]) => ({ name, v, color, tip: `<b>${name}</b><br>${num(v)}% of the planted effect found` })), { min: 0, max: 100, fmt: v => num(v) + '%', name: '46%', val: '52px' });
}
if ($('#reach')) {
  const q = D.doubts.reach;
  barRows($('#reach'), [{ name: '600 routes', note: `${num(q.before)}% of rides`, ...range(q.small) }, { name: `${num(q.routes)} routes`, note: `${num(q.coverage)}% of rides`, ...range(q.big) }], { color: COLOR.trondheim, min: Math.min(-1, Math.floor(Math.min(q.small[1], q.big[1]))), max: Math.max(1, Math.ceil(Math.max(q.small[2], q.big[2]))), fmt: v => pct(v, 1), name: '36%', val: '60px' });
}
if ($('#rest')) {
  const both = 'station and route graph';
  partRows($('#rest'), HAVE.map(k => { const f = F[k], a = f.models['usual level'].r2, b = Math.max(a, f.models[both].r2); return { name: NAME[k], color: COLOR[k], parts: [a, b - a, f.ceiling - b, 100 - f.ceiling], say: num(f.ceiling - b) + '% left' }; }), [{ name: 'Usual level of the stand', shade: 1 }, { name: 'Added by training', shade: .55 }, { name: 'Still to win', color: '#b9b9b6', open: true }, { name: 'Luck of single riders', color: '#242423', key: '#4a4a48' }]);
}

// ---------- borrowing
if ($('#transfer') && D.transfer) borrowing($('#transfer'), D.transfer);

settle();
