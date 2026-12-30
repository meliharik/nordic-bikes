const KEY = 'voice';

/** Two explanations of the same screen, one for everybody and one for specialists. A choice holds for all screens and
 *  all pages. An address with ?technical opens a page with the second one. */
export function voices(S) {
  const buttons = [...document.querySelectorAll('[data-voice]')],
    set = v => {
      document.body.classList.toggle('technical', v === 'tech');
      for (const b of buttons) b.setAttribute('aria-pressed', String(b.dataset.voice === v));
    };
  let v = new URLSearchParams(location.search).has('technical') ? 'tech' : null;
  try {
    v ||= localStorage.getItem(KEY); // some browsers refuse to remember anything
  } catch {}
  set(v === 'tech' ? 'tech' : 'plain');
  for (const b of buttons)
    b.addEventListener('click', () => {
      set(b.dataset.voice);
      try {
        localStorage.setItem(KEY, b.dataset.voice);
      } catch {}
      S.layout(); // the words take more or less room now
      if (S.narrow) S.now?.look?.();
      S.wake();
    });
}
