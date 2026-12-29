import { $ } from './lib.js';

/** The fields of a table that Python wrote. Only a field with a comma or a quote stands in quotes. */
function rows(text) {
  return text
    .trimEnd()
    .split('\n')
    .map(line =>
      [...line.matchAll(/(?:^|,)(?:"((?:[^"]|"")*)"|([^,]*))/g)].map(m => m[1]?.replaceAll('""', '"') ?? m[2]),
    );
}
const safe = s => s.replaceAll('&', '&amp;').replaceAll('<', '&lt;'),
  words = s => safe(s.replaceAll('_', ' ').replace(/ percent$/, ', %')),
  figure = s => /^-?[\d.]+$/.test(s);

/** Behind every drawing: what it shows, how it was measured, and its numbers as a table. Without this script the link
 *  is a plain download of the same table. */
export function notes() {
  const box = $('#note'),
    body = $('#note .body'),
    seen = new Map();
  const table = async (url, place) => {
    if (!seen.has(url))
      seen.set(
        url,
        fetch(url).then(r => (r.ok ? r.text() : Promise.reject(new Error(r.status)))),
      );
    try {
      const [head, ...list] = rows(await seen.get(url)),
        right = head.map((_, i) => list.every(q => !q[i] || figure(q[i])));
      const line = (q, tag) =>
        q.map((v, i) => `<${tag}${right[i] ? ' class="r"' : ''}>${tag === 'th' ? words(v) : safe(v)}</${tag}>`);
      place.innerHTML = `<table><thead><tr>${line(head, 'th').join('')}</tr></thead><tbody>${list.map(q => `<tr>${line(q, 'td').join('')}</tr>`).join('')}</tbody></table>`;
    } catch {
      seen.delete(url);
      place.textContent = 'The table could not be loaded. The download above still works.';
    }
  };
  for (const a of document.querySelectorAll('.how'))
    a.addEventListener('click', e => {
      if (e.metaKey || e.ctrlKey || e.shiftKey) return;
      e.preventDefault();
      const s = a.closest('section');
      body.replaceChildren($(`#n-${s.id}`).content.cloneNode(true));
      $('h2', body).textContent = $('h2', s).textContent;
      $('.csv', body).href = a.href;
      box.showModal();
      box.scrollTop = 0;
      table(a.href, $('.table', body));
    });
  box.addEventListener('click', e => {
    if (e.target === box) box.close(); // outside of the text
  });
}
