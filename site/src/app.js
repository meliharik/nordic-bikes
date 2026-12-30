import { $, calm } from './lib.js';
import { Stage } from './stage.js';
import { picture, doors } from './photo.js';
import { notes } from './notes.js';
import { voices } from './voice.js';
import * as scenes from './scenes/index.js';

const D = JSON.parse($('#data').textContent),
  S = new Stage(D),
  all = {},
  parts = [...document.querySelectorAll('main > section')];
for (const p of parts) {
  all[p.id] = p.dataset.photo
    ? picture(p)
    : 'doors' in p.dataset
      ? doors(S, D, p)
      : scenes[p.id === 'calm' ? 'calmer' : p.id](S, D);
  Object.assign(all[p.id], { id: p.id, el: p });
}
S.scenes = Object.values(all);

const groups = []; // chapters, each with a short line for every screen in it
for (const p of parts) {
  if (groups.at(-1)?.name !== p.dataset.part) groups.push({ name: p.dataset.part, list: [] });
  groups.at(-1).list.push(p);
}
$('#nav').innerHTML = groups
  .map(
    q =>
      `<li style="--n:${q.list.length}"><a class="part" href="#${q.list[0].id}">${q.name}</a><div class="steps">${q.list.map(p => `<a href="#${p.id}" aria-label="${$('h1, h2', p).textContent}"></a>`).join('')}</div></li>`,
  )
  .join('');
const steps = [...document.querySelectorAll('#nav .steps a')];

let at = null,
  soon = 0;
const over = $('#over');
S.layout = () => {
  // where the text begins right now, so that the dark behind it can follow
  const p = at && $('.panel', at);
  if (!p) return;
  const top =
    p.offsetTop - (S.narrow ? Math.max(0, Math.min(scrollY - at.offsetTop, at.offsetHeight - innerHeight)) : 0);
  if (top - 6 !== S.low) {
    S.low = top - 6;
    document.documentElement.style.setProperty('--ph', innerHeight - top + 'px');
    S.wake();
  }
};
function choose() {
  const y = scrollY + innerHeight / 2,
    p = parts.findLast(q => q.offsetTop <= y) || parts[0];
  if (p === at) return;
  at?.classList.remove('now');
  at = p;
  p.classList.add('now');
  document.body.classList.toggle('on', p !== parts[0]);
  const k = parts.indexOf(p);
  steps.forEach((a, i) => {
    a.classList.toggle('past', i < k);
    i === k ? a.setAttribute('aria-current', 'step') : a.removeAttribute('aria-current');
  });
  document.querySelectorAll('#nav li').forEach((l, i) => l.classList.toggle('here', groups[i].list.includes(p)));
  over.style.cursor = all[p.id].cursor || 'default';
  S.layout();
  S.show(all[p.id]);
}
addEventListener(
  'scroll',
  () => {
    cancelAnimationFrame(soon);
    soon = requestAnimationFrame(() => {
      choose();
      if (S.narrow) S.layout();
    });
  },
  { passive: true },
);
addEventListener('resize', () => {
  choose();
  S.layout();
});

const pos = e => {
  const b = over.getBoundingClientRect();
  return [e.clientX - b.left, e.clientY - b.top];
};
over.addEventListener('pointermove', e => {
  if (e.pointerType !== 'touch') S.now?.move?.(...pos(e), e);
});
over.addEventListener('pointerleave', () => S.now?.away?.());
over.addEventListener('click', e => S.now?.click?.(...pos(e), e));
const repo = $('.give').href;
addEventListener('keydown', e => {
  // arrows go from screen to screen, except where a slider needs them. S gives a star
  if (e.target.matches('input, select') || $('#note').open || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === 's' || e.key === 'S') {
    $('.stars').classList.add('given');
    return open(repo, '_blank', 'noopener');
  }
  const d = { ArrowDown: 1, PageDown: 1, ArrowUp: -1, PageUp: -1 }[e.key];
  if (!d) return;
  const below = at.offsetTop + at.offsetHeight - scrollY - innerHeight,
    above = scrollY - at.offsetTop,
    more = d > 0 ? below : above; // a long screen is read to its end first
  if (more > 12) {
    e.preventDefault();
    return scrollBy({ top: d * Math.min(more, innerHeight * 0.8), behavior: calm ? 'auto' : 'smooth' });
  }
  const p = parts[parts.indexOf(at) + d];
  if (!p) return;
  e.preventDefault();
  p.scrollIntoView();
});
notes();
voices(S);
$('.stars').addEventListener('click', () => $('.stars').classList.add('given'));
$('#copy').onclick = async e => {
  const b = e.currentTarget,
    c = $('.term code');
  try {
    await navigator.clipboard.writeText(c.textContent);
    b.textContent = 'Copied';
  } catch {
    getSelection().selectAllChildren(c);
    b.textContent = 'Selected';
  }
  setTimeout(() => {
    b.textContent = 'Copy';
  }, 2200);
};
document.fonts.ready.then(() => {
  choose();
  S.layout();
  S.wake();
});
