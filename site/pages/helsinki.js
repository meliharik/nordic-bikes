import { $, h, s, load, whenNear, num, pct, signed, clock, lines, barRows, dotRows, explained, columns, week, calendar, pick, legend, tip, untip, stationMap, decode, place, trace, ticks, Exposure, chrome, settle, COLOR, INK, DAYS, MONTHS, esc } from './site.js';

const D = await load('page.json'), C = D.cities.helsinki, GOLD = COLOR.helsinki, SOFT = '#a6a6a3';
chrome();
const water = load('water_helsinki.json'), H24 = [...Array(24).keys()], sum = v => v.reduce((a, b) => a + b, 0);
const HOURS = { dom: [0, 23], ticks: [0, 6, 9, 12, 16, 20], fmt: String, tip: clock };

// ---------- hero
{
  const hero = new Exposure($('.hero'), { seconds: 84, layout: (w, H) => w > 900 ? [{ x: w * .26, y: 78, w: w * .72, h: H - 230 }] : [{ x: 12, y: 110, w: w - 24, h: H * .46 }] });
  const [day, w] = await Promise.all([load('day_helsinki.json'), water]);
  const d = new Date(day.start.slice(0, 10) + 'T00:00Z');
  $('.hero .where').textContent = `Helsinki, ${DAYS[(d.getUTCDay() + 6) % 7]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}, the busiest day it ever had`;
  hero.show([{ day, water: w, color: GOLD, marks: [], open: 8.5, fade: .07 }]);
}

// ---------- diary
{
  const E = D.crowd.diary, from = e => new Date(e.from.replace(' ', 'T') + ':00Z'), hour = (e, i) => new Date(from(e).getTime() + i * 36e5).getUTCHours();
  const between = (e, a, b) => { let n = 0, u = 0; for (let i = 0; i < e.hours; i++) { const q = hour(e, i); if (a < b ? q >= a && q < b : q >= a || q < b) { n += e.trips[i]; u += e.usual[i]; } } return [n, Math.round(u)]; };
  const S = {
    gold: ['World champions', 'arrivals at Esplanadi and Senate Square', e => { const [n, u] = between(e, 23, 1); return `Finland had just beaten Canada in the ice hockey final. In the two hours around midnight ${num(n)} bikes came to the centre. Usually it is ${u < 3 ? 'one or two' : num(u)}.`; }],
    moon: ['The moon goes dark', 'departures at six stands on the shore', e => { const [n, u] = between(e, 23, 24); return `A total eclipse, deepest at 23:22. Between eleven and midnight ${num(n)} bikes left the waterfront. On other Fridays it is ${num(u)}.`; }, e => [{ from: 5.5, to: 7.22 }]],
    picnic: ['The picnic', 'arrivals at three stands around Kaivopuisto', e => { const [n, u] = between(e, 10, 18); return `On the morning of Vappu the city meets on a hill by the sea. ${num(n)} bikes came between ten and six, on a normal Wednesday it is ${num(u)}.`; }],
    flow: ['Flow Festival', 'rides at the two stands by the gates', e => { const [n] = between(e, 0, 2), [m] = between(e, 2, 3); return `${num(n)} rides in the two hours after midnight. In the next hour only ${m}: by two o'clock there was probably no bike left to take.`; }],
    stadium: ['Coldplay', 'rides at two stands by the Olympic Stadium', e => { const [n, u] = between(e, 23, 24); return `The second of four sold out nights. The hour from eleven has ${num(n)} rides instead of ${num(u)}.`; }],
    rave: ['A summer without clubs', 'departures from the bridge to Mustikkamaa', e => { const [n] = between(e, 2, 3); return `${num(n)} bikes leave an island of forest and beach between two and three in the morning. Helsinki danced outdoors that year.`; }] };
  for (const [k, [title, what, say, shade]] of Object.entries(S)) {
    const e = E[k], d = from(e), box = h('div', { class: 'plot' }), top = Math.max(...e.trips) * 1.05, T = ticks(0, top, 3);
    $('#diaryplots').append(h('div', {}, h('h3', {}, title), h('p', { class: 'sub', style: 'margin-bottom:6px' }, `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}, ${what}`), box, h('p', { class: 'small', style: 'margin-top:8px' }, say(e))));
    const lab = []; for (let i = 0; i < e.hours; i++) if (hour(e, i) % 4 === 0) lab.push([i, clock(hour(e, i))]);
    columns(box, { h: 200, top: 8, v: e.trips, ref: e.usual, y: { max: top, ticks: T, fmt: num }, shade: shade ? shade(e) : [], x: lab.filter(q => q[0] > 0 && q[0] < e.hours - .5), color: () => GOLD, tip: i => `<b>${clock(hour(e, i))} to ${clock(hour(e, i) + 1)}</b><br>${num(e.trips[i])} rides, usually ${num(e.usual[i])}`, aria: `${title}: ${what}, hour by hour` });
  }
}

// ---------- the party that moves
whenNear($('#party'), async () => {
  const [K, w] = await Promise.all([load('kallio.json'), water]), L = K.lines.map(l => decode(l, 4)), P = D.party, ctr = [60.1862, 24.9510], xy = place(C.center)(...ctr);
  const SAID = { 2019: 'Closed streets that year: Alppikatu, Kirstinkatu, Castréninkatu and Ensi linja.', 2023: 'Closed streets that year: Hämeentie and Helsinginkatu.', 2025: 'Announced place that year: Tokoinranta and Toinen linja.' };
  let y = 0, again = () => {};
  const st = P[0].stands.map(q => ({ name: q[0], lat: q[1], lon: q[2] }));
  const show = i => { y = i; again(); };
  const all = new Map(); for (const p of P) for (const q of p.stands) all.set(q[0], { name: q[0], lat: q[1], lon: q[2] });
  const names = [...all.values()], big = Math.max(...P.flatMap(p => p.stands.map(q => q[3] - q[4])));
  again = stationMap($('#party'), { center: C.center, stations: names, water: w, h: v => Math.max(330, Math.min(620, v * .77)), focus: [[xy[0] - 1000, xy[1] - 560], [xy[0] + 1000, xy[1] + 980]], pad: { t: 0, b: 0, l: 0, r: 0 }, aria: 'Map of Kallio with the extra arrivals on the day of the block party', paint: a => {
    if (!a.under.childNodes.length) { const main = L.filter((_, i) => K.main[i]), rest = L.filter((_, i) => !K.main[i]); a.under.append(s('path', { d: rest.map(l => trace(l, a.f)).join(''), fill: 'none', stroke: '#1f1f1e', 'stroke-width': 1 }), s('path', { d: main.map(l => trace(l, a.f)).join(''), fill: 'none', stroke: '#353533', 'stroke-width': 1.8 })); }
    a.dots.replaceChildren(); a.over.replaceChildren();
    const p = P[y], rows = p.stands.map(q => ({ name: q[0], n: q[3], u: q[4], ex: q[3] - q[4] })).sort((p, q) => q.ex - p.ex), at = new Map(names.map((q, i) => [q.name, i]));
    const k = Math.min(a.W, 700) / 700, put = [];
    rows.forEach((q, r) => { const [cx, cy] = a.xy(at.get(q.name)), rad = q.ex > 0 ? 4 + 42 * k * Math.sqrt(q.ex / big) : 3, hot = q.ex > 25; const c = s('circle', { cx, cy, r: rad, fill: hot ? GOLD : '#5a5a58', 'fill-opacity': hot ? .5 : .8, stroke: hot ? GOLD : 'none', 'stroke-width': 1.5 }); c.onpointermove = e => tip(`<b>${esc(q.name)}</b><br>${num(q.n)} arrivals, usually ${num(q.u)}`, e.clientX, e.clientY); c.onpointerleave = untip; a.dots.append(c); if (r < 3) put.push([cx, cy, q.name.trim(), rad]); });
    for (const [cx, cy, t, rad] of put) { const left = cx > a.W * .7; const e = s('text', { x: cx + (left ? -rad - 7 : rad + 7), y: cy + 5, 'text-anchor': left ? 'end' : 'start', class: 'on', stroke: '#000', 'stroke-width': 4, 'paint-order': 'stroke' }); e.textContent = t; a.over.append(e); }
    const d = new Date(p.date + 'T00:00Z');
    $('#partynote').textContent = `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${p.year}, extra arrivals between noon and ten in the evening. ${SAID[p.year] || 'I found no announcement for this year, so this is the word of the bikes alone.'}`;
  } });
  pick($('#partypick'), P.map(p => ({ name: String(p.year) })), (_, i) => show(i), P.findIndex(p => p.year === 2025));
});
{
  const Y = D.crowd.yearly, q = (k, name, color) => ({ name, color, x: Y[k].map(v => v.year), y: Y[k].map(v => v.trips / v.usual), dots: true });
  lines($('#yearly'), { h: 230, direct: false, series: [q('picnic', 'Picnic on 1 May', GOLD), q('flow', 'Flow Festival', SOFT)], x: { dom: [2017.7, 2025.3], ticks: [2018, 2020, 2022, 2024], fmt: String }, y: { dom: [0, 18], ticks: [0, 5, 10, 15], fmt: v => v ? v + '×' : '0', tip: v => num(v, 1) + ' times the usual' } });
}

// ---------- years
calendar($('#calendar'), C.daily, GOLD, { row: 30 });
lines($('#left'), { h: 330, series: [{ name: 'Helsinki', color: GOLD, x: H24.slice(6), y: C.left.workday.slice(6), width: 2.6 }, { name: 'Oslo', color: COLOR.oslo, x: H24.slice(6), y: D.others.oslo.slice(6) }, { name: 'Bergen', color: COLOR.bergen, x: H24.slice(6), y: D.others.bergen.slice(6) }], x: { ...HOURS, dom: [6, 23] }, y: { dom: [-80, 0], ticks: [-80, -60, -40, -20, 0], fmt: v => pct(v) } });

// ---------- strike
lines($('#strikehours'), { h: 300, series: [{ name: 'Strike', color: GOLD, x: H24, y: C.strike.hours.special }, { name: 'Normal', color: SOFT, dash: true, x: H24, y: C.strike.hours.normal }], x: HOURS, y: { dom: [0, 1400], ticks: [0, 400, 800, 1200], fmt: num } });
barRows($('#strikekm'), C.strike.distance.map(q => ({ name: q.from < .1 ? 'Under 1 km' : q.to > 20 ? 'Over 5 km' : `${q.from} to ${q.to} km`, v: (q.special / q.normal - 1) * 100, tip: `<b>${num(q.special)} rides a day</b><br>normally ${num(q.normal)}` })), { color: GOLD, fmt: v => pct(v), min: -20, max: 65, name: '30%' });

// ---------- metro
lines($('#rail'), { h: 300, series: [{ name: 'End there', color: GOLD, x: H24, y: C.rail.to }, { name: 'Start there', color: SOFT, x: H24, y: C.rail.from }], x: HOURS, y: { dom: [0, 60], ticks: [0, 20, 40, 60], fmt: v => v + '%', tip: v => num(v) + '%' } });

// ---------- half an hour more
{
  const x = [...Array(70).keys()], q = (y, color) => ({ name: y, color, x, y: C.limit[y].minutes.slice(0, 70) });
  lines($('#minutes'), { series: [q('2023', SOFT), q('2024', GOLD)], direct: false, marks: [{ x: 30, label: 'Limit in 2023', dy: 60 }, { x: 60, label: 'Limit in 2024', dy: 60, left: true }], x: { dom: [0, 69], ticks: [0, 10, 20, 30, 40, 50, 60], fmt: v => v + ' min', tip: v => `${v} to ${v + 1} minutes` }, y: { dom: [0, 7.5], ticks: [0, 2, 4, 6], fmt: v => v + '%', tip: v => num(v, 2) + '%' } });
}

// ---------- weather
{
  const w = C.weather.temp;
  lines($('#temp'), { series: [{ color: GOLD, x: w.x, y: w.mid, lo: w.lo, hi: w.hi }], x: { dom: [-1, 26], ticks: [0, 5, 10, 15, 20, 25], fmt: v => v + '°', tip: v => num(v, 1) + ' °C' }, y: { dom: [-60, 40], ticks: [-60, -40, -20, 0, 20, 40], fmt: v => pct(v) } });
}
dotRows($('#moments'), Object.entries(C.rain.slots).map(([k, v]) => ({ name: k[0].toUpperCase() + k.slice(1).replace(/(\d+) to (\d+)/, (_, a, b) => `${a} to ${b}`), vs: [v.light, v.steady, v.heavy] })), { keys: [{ name: 'Light rain', color: '#7d5f10' }, { name: 'Steady', color: GOLD }, { name: 'Heavy', color: '#f3d27a' }], min: -65, max: 0, ticks: [-60, -40, -20, 0], fmt: v => pct(v), name: '38%' });
explained($('#explained'), D.explained);

// ---------- holidays
barRows($('#holidays'), C.holidays.map(q => ({ name: q.name === 'May Day' ? 'May Day, 1 May' : q.name, v: q.effect })), { color: GOLD, fmt: v => pct(v), min: -50, max: 15, name: '38%' });

// ---------- stations
whenNear($('#typemap'), async () => {
  const w = await water, groups = C.types.groups, act = C.stations.filter(q => q.active && q.type >= 0), max = Math.max(...act.map(q => q.per_day)), lab = Object.fromEntries(groups.map(g => [g.id, g]));
  let on = null, dots = [];
  const look = () => dots.forEach(([d, q]) => d.setAttribute('opacity', on == null || q.type === on ? 1 : .12));
  stationMap($('#typemap'), { center: C.center, stations: act, water: w, h: v => Math.max(300, Math.min(600, v * .56)), paint: a => {
    dots = act.map((q, i) => { const [x, y] = a.xy(i), gain = lab[q.type].am_pull > 0, r = 1.8 + 6.4 * Math.sqrt(q.per_day / max), d = s('circle', { cx: x, cy: y, r, fill: gain ? GOLD : '#000', stroke: gain ? '#000' : GOLD, 'stroke-width': gain ? .8 : 1.4 }); d.onpointermove = e => tip(`<b>${esc(q.name)}</b><br>${lab[q.type].label}<br>${num(q.per_day)} rides a day`, e.clientX, e.clientY); d.onpointerleave = untip; a.dots.append(d); return [d, q]; });
    look();
  }, aria: 'Stands in Helsinki and Espoo by group' });
  const host = $('#types');
  for (const g of groups) {
    const box = h('div', { class: 'plot' });
    host.append(h('div', { onpointerenter: () => { on = g.id; look(); }, onpointerleave: () => { on = null; look(); } }, h('h3', {}, g.label), h('p', { class: 'sub', style: 'margin-bottom:8px' }, `${g.stations} stands, such as ${g.examples.slice(0, 2).join(' and ')}`), box));
    lines(box, { h: 180, legend: false, direct: false, table: false, m: { l: 34, t: 8 }, series: [{ name: 'Leaving', color: SOFT, dash: true, x: H24, y: g.dep }, { name: 'Arriving', color: GOLD, x: H24, y: g.arr }], x: { dom: [0, 23], ticks: [0, 6, 12, 18], fmt: String, tip: clock }, y: { dom: [0, 20], ticks: [0, 10, 20], fmt: v => v + '%', tip: v => num(v, 1) + '%' } });
  }
  legend(host, [['Arriving', GOLD], ['Leaving', SOFT, 'dash']]);
});
barRows($('#demand'), C.demand.features.slice(0, 9).map(f => ({ name: f.name, v: f.effect, lo: f.lo, hi: f.hi })), { color: GOLD, fmt: v => pct(v), min: -48, max: 40, name: '40%' });

// ---------- distance
{
  const g = C.gravity.curve.filter(q => q[0] < 5.01);
  lines($('#gravity'), { h: 300, series: [{ color: GOLD, x: g.map(q => q[0]), y: g.map(q => q[1]) }], x: { dom: [0, 5], ticks: [0, 1, 2, 3, 4, 5], fmt: v => v + ' km', tip: v => num(v, 1) + ' km' }, y: { dom: [0, 100], ticks: [0, 25, 50, 75, 100], fmt: num } });
  const e = (k, m = 1) => { const c = C.gravity.coef[k] * m, z = 1.96 * C.gravity.se[k] * m, f = v => (Math.exp(v) - 1) * 100; return { v: f(c), lo: f(c - z), hi: f(c + z) }; };
  barRows($('#way'), [{ name: 'Cycling infrastructure all the way', ...e('bike_share') }, { name: 'Main road all the way', ...e('main_share') }, { name: '30 metres more of hills', ...e('hilly_10m', 3) }], { color: GOLD, min: -65, max: 140, fmt: v => pct(v), name: '36%' });
}
lines($('#speedplot'), { h: 300, series: [{ name: 'Workday', color: GOLD, x: H24, y: C.ridden.speed_workday }, { name: 'Weekend', color: SOFT, x: H24, y: C.ridden.speed_weekend }], x: HOURS, y: { dom: [10.5, 14], ticks: [11, 12, 13, 14], fmt: v => v + ' km/h', tip: v => num(v, 1) + ' km/h', base: null }, m: { l: 66 } });

// ---------- where is it going
const SLOTS = ['Workday night', 'Workday morning', 'Workday midday', 'Workday afternoon', 'Workday evening', 'Weekend night', 'Weekend morning', 'Weekend midday', 'Weekend afternoon', 'Weekend evening'];
if ($('#demo')) whenNear($('#demo'), async () => {
  const [demo, w] = await Promise.all([load('demo_helsinki.json'), water]), slot = $('#slot'), list = $('#demolist'), nm = Object.fromEntries(C.stations.map(v => [v.sid, v.name]));
  let from = C.stations.find(q => q.name === D.start.helsinki)?.sid ?? +Object.keys(demo)[0], redraw = () => {};
  const st = C.stations.filter(q => q.active), ix = Object.fromEntries(st.map((q, i) => [q.sid, i])), max = Math.max(...st.map(q => q.per_day));
  const say = () => {
    const S = +slot.value, q = demo[from]?.[S];
    $('#slotname').textContent = SLOTS[S]; slot.setAttribute('aria-valuetext', SLOTS[S]);
    list.replaceChildren(h('h3', { style: 'margin:26px 0 10px' }, `From ${nm[from]}`));
    if (!q) { list.append(h('p', { class: 'small' }, 'Too few rides at this time. Try another hour or a bigger dot.')); return; }
    list.append(h('table', {}, h('thead', {}, h('tr', {}, h('th', {}, 'Likely end'), h('th', { class: 'n' }, 'Forecast'), h('th', { class: 'n' }, 'Real'))), h('tbody', {}, q.slice(1).map(([d, p, a]) => h('tr', {}, h('td', {}, d == from ? 'Back to the start' : nm[d]), h('td', { class: 'n' }, num(p) + '%'), h('td', { class: 'n' }, num(a) + '%'))))));
    list.append(h('p', { class: 'small', style: 'margin-top:10px' }, `${num(q[0])} rides left here at this time during the test.`));
  };
  redraw = stationMap($('#demo'), { center: C.center, stations: st, water: w, h: v => Math.max(300, Math.min(600, v * .56)), aria: 'Where rides from a stand in Helsinki are likely to end', paint: a => {
    a.under.replaceChildren(); a.dots.replaceChildren(); a.over.replaceChildren();
    const q = demo[from]?.[+slot.value], [x0, y0] = a.xy(ix[from]);
    st.forEach((v, i) => { const [x, y] = a.xy(i), d = s('circle', { cx: x, cy: y, r: 1.6 + 3.2 * Math.sqrt(v.per_day / max), fill: demo[v.sid] ? '#8f8f8c' : '#3a3a38' }), hit = s('circle', { cx: x, cy: y, r: 7, fill: 'transparent' }); hit.onclick = () => { if (!demo[v.sid]) return; from = v.sid; redraw(); }; hit.onpointermove = e => tip(`<b>${esc(v.name)}</b><br>${demo[v.sid] ? 'Click to start here' : 'Too few rides to test'}`, e.clientX, e.clientY); hit.onpointerleave = untip; a.dots.append(d, hit); });
    for (const [d, p] of (q || []).slice(1).reverse()) { if (ix[d] == null) continue; const [x1, y1] = a.xy(ix[d]); if (d == from) { a.under.append(s('circle', { cx: x0, cy: y0 - 12, r: 12, fill: 'none', stroke: GOLD, 'stroke-width': 1.5 + p / 4 })); continue; } const mx = (x0 + x1) / 2 - (y1 - y0) * .14, my = (y0 + y1) / 2 + (x1 - x0) * .14; a.under.append(s('path', { d: `M${x0} ${y0}Q${mx} ${my} ${x1} ${y1}`, fill: 'none', stroke: GOLD, 'stroke-width': 1.2 + p / 2.6, 'stroke-linecap': 'round', opacity: .9 })); a.over.append(s('circle', { cx: x1, cy: y1, r: 4.5, fill: GOLD, stroke: '#000', 'stroke-width': 1.5 })); }
    a.over.append(s('circle', { cx: x0, cy: y0, r: 6, fill: INK, stroke: '#000', 'stroke-width': 2 }));
    say();
  } });
  slot.oninput = () => redraw();
});
if ($('#destladder')) {
  const M = [['random guess', 'Blind luck'], ['most popular station', 'Always the busiest stands'], ['habit of the origin', 'What usually leaves this stand'], ['habit at this moment', 'The same, for this time of the week'], ['habit, updated nightly', 'The same, refreshed every night'], ['habit and network', 'Habit and neural network together']];
  barRows($('#destladder'), M.map(([k, n]) => ({ name: n, v: C.dest.models[k].top5 * 100 })), { color: GOLD, min: 0, max: Math.ceil(C.dest.models['habit and network'].top5 * 11) * 10, fmt: v => num(v, 1) + '%', name: '44%' });
}

// ---------- ride time
barRows($('#etabars'), [['one speed for everybody', 'One speed for everybody'], ['usual time of the pair', 'Usual time of the pair'], ['boosted trees', 'Boosted trees']].map(([k, n]) => ({ name: n, v: C.eta.models[k].within_2, tip: `<b>${n}</b><br>typical miss ${num(C.eta.models[k].off_by, 1)} minutes` })), { color: GOLD, min: 0, max: 100, fmt: v => num(v) + '%', name: '40%' });

// ---------- how many will leave
if ($('#fc')) {
  const f = C.forecast, q = f.sample.ahead_24, x = q.hour, days = [...new Set(x.map(v => Math.floor(v / 24)))], when = v => new Date(v * 36e5);
  lines($('#fc'), { h: 340, direct: false, series: [{ name: 'Reality', color: SOFT, x, y: q.city, width: 1.6 }, { name: 'Usual level', color: '#6f6f6c', dash: true, x, y: q['usual level'].city, width: 1.4 }, { name: 'Two graph forecast, one day ahead', color: GOLD, x, y: q['station and route graph'].city }], x: { dom: [x[0], x.at(-1)], ticks: days.map(d => d * 24 + 12), fmt: v => { const d = when(v); return `${DAYS[(d.getUTCDay() + 6) % 7].slice(0, 3)} ${d.getUTCDate()}`; }, tip: v => { const d = when(v); return `${DAYS[(d.getUTCDay() + 6) % 7]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}, ${clock(d.getUTCHours())}`; } }, y: { dom: [0, Math.max(...q.city, ...q['station and route graph'].city) * 1.06], ticks: ticks(0, Math.max(...q.city), 4), fmt: num } });
  const R = [['same hour last week', 'Same hour last week'], ['usual level', 'Usual level'], ['boosted trees', 'Boosted trees'], ['network, no graph', 'Network, no graph'], ['station graph', 'Station graph'], ['station and route graph', 'Station and route graph']], top = Math.ceil(f.ceiling * 10) * 10, box = $('#ladder');
  barRows(box, R.map(([m, n]) => ({ name: n, v: Math.max(0, f.models[m].r2 * 100), tip: `<b>${n}</b><br>${num(f.models[m].r2 * 100, 1)}% explained<br>Whole city off by ${num(f.models[m].city_miss)}%` })), { color: GOLD, min: 0, max: top, fmt: v => num(v, 1) + '%', name: '40%', val: '58px' });
  box.querySelectorAll('.track').forEach(t => t.append(h('div', { class: 'zero', style: `left:${f.ceiling * 100 / top * 100}%;background:repeating-linear-gradient(#8f8f8c 0 3px,transparent 3px 6px)` })));
  box.after(h('p', { class: 'small', style: 'margin-top:8px' }, `Ceiling ${num(f.ceiling * 100)}%`));
}

// ---------- lanes in the rain
{
  const N = { way_bike: 'Cycling infrastructure', way_main: 'Main roads', elev: 'Height above the sea', offices: 'Offices', campus: 'University buildings', homes: 'Homes', center: 'Distance from the centre' };
  barRows($('#keep'), C.rain_streets.effects.map(q => ({ name: N[q.key], v: q.effect, lo: q.lo, hi: q.hi })).sort((a, b) => b.v - a.v), { color: GOLD, fmt: v => pct(v, 1), min: -3, max: 7.5, name: '40%' });
}

settle();
