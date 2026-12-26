// Timeline mode: plays the construction phases described in the model's timeline.json.
// Same retiming as make_remap() in the model's scripts/setup_animation.py.
import * as THREE from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';

type Vec3 = [number, number, number];
interface Phase {
  start: number; frames: number; year: string; short: string; date: string; title: string; desc: string;
  bullets: string[]; image: string; caption: string; view: { position: Vec3; target: Vec3 };
  phoneView?: { position: Vec3; target: Vec3 }; // for narrow screens, where the wide view would cut the scene off
  photo?: Photo;
  clock?: { at: string; speed?: number }; // for an exhibit with a running clock: the time of day this phase starts at, and how fast time runs
  backdrop?: 'space' | 'sky'; // a black sky, or a blue one without a ground; default: the studio
  // `at` pins a label to a point on its object, in the object's own axes, so it follows as the object turns.
  // Name an empty or an object the timeline moves: compressing the model re-centers the still ones.
  // `pos` is an offset from the object's origin in the scene's axes.
  callouts: { text: string; object: string; pos?: Vec3; at?: Vec3 }[];
  begin: number; end: number; scale: number;
}
// A historical photograph shown next to the phase's render, with its credit.
interface Photo {
  file: string; // under the model folder, e.g. photos/phase1.jpg
  label: string; // the toggle button, e.g. "1934 photo"
  caption: string;
  credit: string; // who took it and its rights, e.g. "U.S. Army Air Corps. Public domain."
  source: string; // archive and item number
  url: string; // where the source can be checked
}
type Label = { el: HTMLElement; at: () => THREE.Vector3 | null };
export type Timeline = Awaited<ReturnType<typeof createTimeline>>;

const PLAYBACK_SPEED = 0.5; // half speed leaves time to read each phase

export async function createTimeline(o: {
  root: HTMLElement;
  gltf: GLTF;
  scene: THREE.Scene;
  assetBase: string;
  moveCamera: (view: { position: Vec3; target: Vec3 }, instant?: boolean) => void;
  setBackdrop: (name: 'studio' | 'space' | 'sky', onward: boolean) => void;
  setClock?: (at: string, speed?: number) => void;
}) {
  const { root, gltf, assetBase } = o;
  const $ = (sel: string) => root.querySelector(sel) as HTMLElement;
  const data = await fetch(`${assetBase}timeline.json`).then(r => {
    if (!r.ok) throw new Error(`timeline.json: HTTP ${r.status}`);
    return r.json();
  });
  const fps: number = data.fps;
  const phases: Phase[] = data.phases;
  let nextBegin = phases[0].start;
  phases.forEach((p, i) => {
    const authored = (phases[i + 1]?.start ?? data.end ?? 721) - p.start;
    p.begin = nextBegin;
    p.end = p.begin + p.frames - 1;
    p.scale = p.frames / authored;
    nextBegin += p.frames;
  });
  const remap = (f: number) => {
    const p = phases.findLast(q => f >= q.start)!;
    return Math.round(p.begin + (f - p.start) * p.scale);
  };
  const lastFrame = phases.at(-1)!.end;
  // The frame that shows the finished model in Explore and Inside. By default the last; a story that takes
  // the model apart (a rocket dropping its stages) names another, and then nothing is hidden in it.
  const finished: number | undefined = data.finished;

  const mixer = new THREE.AnimationMixer(gltf.scene);
  const actions = gltf.animations.map(clip => {
    const action = mixer.clipAction(clip);
    action.setLoop(THREE.LoopOnce, 1);
    action.clampWhenFinished = true;
    return action.play();
  });
  /**
   * Take the model back from the moving parts, which move the same objects with their own mixers.
   * A mixer skips values it thinks are already set, so without this an opened door stays open.
   */
  const takeOver = () => {
    actions.forEach(a => a.stop().play());
    // Explore hides these objects piece by piece, so show everything in them again; showFrame() then
    // shows or hides the objects themselves.
    for (const v of visibility) v.object!.traverse(n => { if (!n.userData.cutFace) n.visible = true; });
  };
  // [name, show, hide], and more pairs for an object that comes back later. A hide of null means never.
  const visibility = (data.visibility as [string, ...(number | null)[]][])
    .map(([name, ...times]) => ({
      object: gltf.scene.getObjectByName(name),
      spans: times.flatMap((t, i) => (i % 2 ? [] : [[remap(t!), times[i + 1] == null ? Infinity : remap(times[i + 1]!)]])),
    }))
    .filter(v => v.object);

  function showFrame(frame: number) {
    mixer.setTime(Math.min(frame / fps, lastFrame / fps - 1e-4));
    for (const v of visibility) v.object!.visible = v.spans.some(([show, hide]) => frame >= show && frame < hide);
    gltf.scene.updateMatrixWorld(true);
  }

  const reduced = matchMedia('(prefers-reduced-motion: reduce)');

  // --- Panel ---
  let current = 0;
  let frame = phases[0].begin;
  let autoPlay = false;
  let showLabels = true;
  let running = false;
  let setLabels: (labels: Label[]) => void = () => {};

  const buttons = phases.map((p, i) => {
    const b = document.createElement('button');
    b.className = 'milestone';
    b.innerHTML = '<span class="yr"></span><span class="nm"></span>';
    b.querySelector('.yr')!.textContent = p.year;
    b.querySelector('.nm')!.textContent = p.short;
    b.addEventListener('click', () => { setAutoPlay(false); setPhase(i); });
    return b;
  });
  $('[data-milestones]').replaceChildren(...buttons);

  function setPhase(i: number, instant?: boolean) {
    const onward = i === current + 1; // the next step, not a jump
    current = i;
    const p = phases[i];
    frame = p.begin;
    $('[data-phase-date]').textContent = p.date;
    $('[data-phase-title]').textContent = p.title;
    $('[data-phase-desc]').textContent = p.desc;
    $('[data-phase-bullets]').replaceChildren(...p.bullets.map(t => Object.assign(document.createElement('li'), { textContent: t })));
    showFigure();
    buttons.forEach((b, j) => b.setAttribute('aria-pressed', String(j === i)));
    // Keep the current step in sight where the row of steps scrolls.
    const row = $('[data-milestones]');
    const [r, b] = [row.getBoundingClientRect(), buttons[i].getBoundingClientRect()];
    row.scrollBy({ left: b.left + b.width / 2 - r.left - r.width / 2, behavior: reduced.matches ? 'auto' : 'smooth' });
    setLabels(p.callouts.flatMap(c => {
      const obj = gltf.scene.getObjectByName(c.object);
      if (!obj) return [];
      const el = Object.assign(document.createElement('div'), { className: 'callout', textContent: c.text });
      const offset = new THREE.Vector3(...(c.at ?? c.pos ?? [0, 0, 0]));
      const spot = new THREE.Vector3();
      const place = () => (c.at ? obj.localToWorld(spot.copy(offset)) : obj.getWorldPosition(spot).add(offset));
      return [{ el, at: () => (showLabels && obj.visible ? place() : null) }];
    }));
    o.setBackdrop(p.backdrop ?? 'studio', onward);
    if (p.clock) o.setClock?.(p.clock.at, p.clock.speed);
    o.moveCamera((matchMedia('(max-width: 760px)').matches && p.phoneView) || p.view, instant);
  }

  // The figure shows the historical photo when the phase has one, or the model's render.
  let figView: 'photo' | 'render' = 'photo';
  const figViews = $('[data-fig-views]');
  const viewBtns = [...figViews.querySelectorAll<HTMLButtonElement>('[data-fig-view]')];
  viewBtns.forEach(b => b.addEventListener('click', () => {
    figView = b.dataset.figView as 'photo' | 'render';
    showFigure();
  }));
  function showFigure() {
    const p = phases[current];
    const photo = figView === 'photo' ? p.photo : undefined;
    figViews.hidden = !p.photo;
    if (p.photo) viewBtns[0].textContent = p.photo.label;
    viewBtns.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.figView === (p.photo ? figView : 'render'))));
    const img = $('[data-phase-img]') as HTMLImageElement;
    img.src = assetBase + (photo ? photo.file : p.image);
    img.alt = photo ? photo.caption : p.caption;
    img.classList.toggle('is-photo', !!photo);
    $('[data-phase-caption]').textContent = photo ? photo.caption : p.caption;
    const credit = $('[data-phase-credit]');
    if (photo) {
      const link = Object.assign(document.createElement('a'), { href: photo.url, textContent: photo.source, target: '_blank', rel: 'noopener' });
      credit.replaceChildren(`Photo: ${photo.credit} `, link, '.');
    } else {
      credit.replaceChildren(p.photo ? 'Render of the 3D model.' : '');
    }
  }

  // Clicking the picture opens it large, with its caption and credit.
  const lightbox = $('[data-lightbox]') as HTMLDialogElement;
  $('[data-fig-zoom]').addEventListener('click', () => {
    const img = $('[data-phase-img]') as HTMLImageElement;
    const big = $('[data-lightbox-img]') as HTMLImageElement;
    big.src = img.src;
    big.alt = img.alt;
    const credit = Object.assign(document.createElement('span'), { className: 'credit' });
    credit.append(...[...$('[data-phase-credit]').childNodes].map(n => n.cloneNode(true)));
    $('[data-lightbox-caption]').replaceChildren($('[data-phase-caption]').textContent ?? '', credit);
    setAutoPlay(false);
    lightbox.showModal();
  });
  $('[data-lightbox-close]').addEventListener('click', () => lightbox.close());
  lightbox.addEventListener('click', e => { if (e.target === lightbox) lightbox.close(); }); // click outside the picture

  const autoBtn = $('[data-autoplay]');
  function setAutoPlay(on: boolean) {
    autoPlay = on;
    autoBtn.textContent = on ? 'Pause' : 'Play all phases';
    autoBtn.setAttribute('aria-pressed', String(on));
  }
  autoBtn.addEventListener('click', () => setAutoPlay(!autoPlay));
  const labelsBtn = $('[data-labels-toggle]');
  labelsBtn.addEventListener('click', () => {
    showLabels = !showLabels;
    labelsBtn.setAttribute('aria-pressed', String(showLabels));
  });

  return {
    showFinished() {
      takeOver();
      showFrame(finished === undefined ? lastFrame : remap(finished));
      if (finished !== undefined) for (const v of visibility) v.object!.visible = true;
    },
    start(labelSetter: (labels: Label[]) => void) {
      setLabels = labelSetter;
      running = true;
      takeOver();
      setPhase(current);
    },
    stop() {
      running = false;
      setAutoPlay(false);
    },
    tick(dt: number) {
      if (!running) return;
      const p = phases[current];
      frame += dt * fps * PLAYBACK_SPEED;
      if (frame >= p.end) {
        frame = p.end;
        if (autoPlay) setPhase((current + 1) % phases.length);
      }
      showFrame(reduced.matches ? phases[current].end : frame);
    },
  };
}
