// History tab: an exhibit's story in pictures, from the model's history.json. The page carries every
// milestone in its HTML; this shows one at a time. It works without the 3D viewer, so the story is
// still there in a browser that has no 3D graphics or while the model is loading.

export function createHistory(root: HTMLElement) {
  const all = <T extends HTMLElement>(sel: string, from: ParentNode = root) => [...from.querySelectorAll<T>(sel)];
  const stage = root.querySelector<HTMLElement>('[data-stage]')!;
  const board = root.querySelector<HTMLElement>('[data-history]');
  if (!board) return;

  const tabs = all<HTMLButtonElement>('[role="tab"][data-mode]');
  const buttons = all<HTMLButtonElement>('[data-history-go]');
  const stories = all('[data-history-story]');
  const galleries = all('[data-history-pictures]');
  const previous = root.querySelector<HTMLButtonElement>('[data-history-previous]')!;
  const next = root.querySelector<HTMLButtonElement>('[data-history-next]')!;
  let current = 0;

  function showPicture(gallery: HTMLElement, index: number) {
    all('[data-history-picture]', gallery).forEach((f, i) => { f.hidden = i !== index; });
    all('[data-history-view]', gallery).forEach((b, i) => b.setAttribute('aria-pressed', String(i === index)));
  }
  galleries.forEach(g => all('[data-history-view]', g).forEach((b, i) => b.addEventListener('click', () => showPicture(g, i))));

  function go(index: number) {
    current = index;
    stories.forEach((s, i) => { s.hidden = i !== index; });
    galleries.forEach((g, i) => { g.hidden = i !== index; });
    showPicture(galleries[index], 0);
    buttons.forEach((b, i) => b.setAttribute('aria-pressed', String(i === index)));
    previous.disabled = index === 0;
    next.disabled = index === buttons.length - 1;
    // Bring the milestone into view along the strip, without scrolling the page.
    const strip = buttons[index].parentElement!;
    const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
    strip.scrollTo({ left: buttons[index].offsetLeft - (strip.clientWidth - buttons[index].offsetWidth) / 2, behavior: reduced ? 'auto' : 'smooth' });
    // Load the neighbours too, so stepping through is quick.
    for (const g of [galleries[index], galleries[index - 1], galleries[index + 1]]) if (g) all<HTMLImageElement>('img', g).forEach(img => { img.loading = 'eager'; });
  }
  buttons.forEach((b, i) => b.addEventListener('click', () => go(i)));
  previous.addEventListener('click', () => go(Math.max(0, current - 1)));
  next.addEventListener('click', () => go(Math.min(buttons.length - 1, current + 1)));

  // The viewer switches the panels too once the model has loaded; until then this does it.
  function setMode(mode: string) {
    const on = mode === 'history';
    tabs.forEach(t => t.setAttribute('aria-selected', String(t.dataset.mode === mode)));
    all('[data-panel]').forEach(p => { p.hidden = p.dataset.panel !== mode; });
    board!.hidden = !on;
    stage.classList.toggle('history-on', on);
    if (on) go(current);
  }
  tabs.forEach(t => t.addEventListener('click', () => setMode(t.dataset.mode!)));

  board.addEventListener('keydown', e => {
    if (e.key === 'ArrowLeft') previous.click();
    else if (e.key === 'ArrowRight') next.click();
    else return;
    e.preventDefault();
    e.stopPropagation(); // the stage's own arrow keys turn the model
  });
}
