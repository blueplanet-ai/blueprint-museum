// Moving parts in Explore and Inside: buttons that play a piece of the model's own animation,
// such as opening the shuttle's payload bay doors. Each part names the objects it moves and one
// Blender frame per state (Closed, Open; or Up, Level, Down). Going to a state replays the
// animation from the current frame to that state's frame, so linked parts (gear and gear doors)
// move in the order they were animated.
import * as THREE from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';

export interface MovingPart {
  name: string;
  states: string[]; // button labels, e.g. [Closed, Open] or [Up, Level, Down]
  frames: number[]; // the Blender frame of each state
  rest?: number; // index of the state the finished model shows (default 0)
  objects: string[]; // object-name prefixes this part moves
  reveal?: boolean; // the objects are hidden in Explore and show only away from rest (a drag chute)
  conceal?: boolean; // the objects show only at rest: the other state takes them off (a wing's fabric)
  loop?: boolean; // the second state repeats the animation until the first is chosen (rolling wheels)
  view?: { position: [number, number, number]; target: [number, number, number] }; // the camera away from rest, for a part that travels (a takeoff)
  needs?: string; // another part that must be out of its rest state first (the arm needs the doors open)
  scene?: string; // the scene it belongs to, in an exhibit with more than one
}

const FPS = 30;
const SPEED = 0.5; // half speed, like the timeline, so the motion is easy to follow
const RAMP = 0.8; // seconds for a looping part to reach full speed, or to coast to a stop

export function createMovingParts(o: { root: HTMLElement; gltf: GLTF; parts: MovingPart[]; onTravel: () => void }) {
  const { gltf } = o;
  const startsWithAny = (name: string, prefixes: string[]) => prefixes.some(p => name.startsWith(p));
  const parts = o.parts.map(part => {
    // The tracks of every clip that move this part's objects, gathered into one clip.
    const tracks = gltf.animations.flatMap(c => c.tracks).filter(t => {
      const node = THREE.PropertyBinding.parseTrackName(t.name).nodeName;
      return startsWithAny(node, part.objects);
    });
    const mixer = new THREE.AnimationMixer(gltf.scene);
    const clip = new THREE.AnimationClip(part.name, -1, tracks);
    clip.duration += 1; // a clip repeats once it reaches its end, so a state on the very last frame would jump back to the start
    const action = mixer.clipAction(clip);
    action.play();
    const shown: THREE.Object3D[] = [];
    if (part.reveal || part.conceal) gltf.scene.traverse(n => { if (startsWithAny(n.name, part.objects)) shown.push(n); });
    const rest = part.rest ?? 0;
    return { ...part, rest, mixer, action, shown, state: rest, frame: part.frames[rest], pace: 0, buttons: [] as HTMLButtonElement[] };
  });
  type Part = (typeof parts)[number];
  const byName = new Map(parts.map(p => [p.name, p]));

  const target = (p: Part) => p.frames[p.state];
  const settled = (p: Part) => (p.loop ? p.state === p.rest && p.pace === 0 : p.frame === target(p));
  function apply(p: Part) {
    p.mixer.setTime(p.frame / FPS);
    const out = p.frame !== p.frames[p.rest];
    for (const n of p.shown) n.visible = p.conceal ? !out : out;
  }

  // States a point of interest has changed for the visitor, and what to put back afterwards.
  const borrowed = new Map<Part, number>();
  function giveBack() {
    for (const [p, state] of borrowed) set(p, state);
    borrowed.clear();
  }

  function set(p: Part, state: number) {
    p.state = state;
    p.buttons.forEach((b, i) => b.setAttribute('aria-pressed', String(i === state)));
    // Keep dependent parts consistent: move what this part needs, put back what needs this part.
    const need = p.needs ? byName.get(p.needs) : undefined;
    if (need && state !== p.rest && need.state === need.rest) set(need, need.rest === 0 ? 1 : 0);
    if (state === p.rest) for (const q of parts) if (q.needs === p.name && q.state !== q.rest) set(q, q.rest);
  }

  o.root.querySelectorAll<HTMLElement>('[data-moving-part]').forEach((row, i) => {
    const p = parts[i];
    if (!p) return;
    p.buttons = [...row.querySelectorAll<HTMLButtonElement>('button')];
    p.buttons.forEach((b, j) => b.addEventListener('click', () => {
      const changed = p.state !== j;
      borrowed.delete(p);
      set(p, j);
      if (p.view && changed) o.onTravel();
    }));
  });

  let scene: string | undefined;
  const here = (p: Part) => !p.scene || p.scene === scene;

  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  return {
    /** Offer only the parts of the scene on show. */
    setScene(name: string) {
      scene = name;
      o.root.querySelectorAll<HTMLElement>('[data-moving-part]').forEach((row, i) => { row.hidden = !here(parts[i]); });
    },
    /** Put every part in its chosen state at once (after the timeline has moved things). */
    applyAll() {
      for (const p of parts) {
        // The timeline moves the same objects with its own mixer. A mixer skips values it thinks
        // are already set, so start afresh or the parts would stay where the timeline left them.
        p.action.stop().play();
        if (!p.loop) p.frame = target(p);
        apply(p);
      }
    },
    /**
     * Put parts in the states a point of interest needs, e.g. { Bodywork: 'Off' }, and put back
     * any that an earlier point changed. A part the visitor then moves themselves is left alone.
     */
    lend(states: Record<string, string> = {}) {
      for (const [p, state] of borrowed) if (!(p.name in states)) { set(p, state); borrowed.delete(p); }
      for (const [name, label] of Object.entries(states)) {
        const p = byName.get(name);
        const state = p?.states.indexOf(label) ?? -1;
        if (!p || state < 0 || p.state === state) continue;
        if (!borrowed.has(p)) borrowed.set(p, p.state);
        set(p, state);
      }
    },
    giveBack,
    /** The camera for a part that has travelled away from its rest state, if any. */
    travelView: () => parts.find(p => p.view && p.state !== p.rest && here(p))?.view,
    /** Bring travelled parts straight back, for views that look at a fixed place. */
    recall() {
      for (const p of parts) if (p.view && p.state !== p.rest) { borrowed.delete(p); set(p, p.rest); p.frame = target(p); apply(p); }
    },
    /** Advance any part that is still moving. */
    tick(dt: number) {
      let any = false;
      for (const p of parts) {
        if (settled(p)) continue;
        const need = p.needs ? byName.get(p.needs) : undefined;
        // A part that needs another (the arm, the doors) moves out once that one has finished,
        // and the needed part goes back only once the parts that need it are home.
        if (need && p.state !== p.rest && !settled(need)) continue;
        if (p.state === p.rest && parts.some(q => q.needs === p.name && !settled(q))) continue;
        if (p.loop) {
          // Always forward: speed up while running, coast to a stop wherever the part is.
          const change = dt / RAMP;
          p.pace = p.state === p.rest ? Math.max(0, p.pace - change) : Math.min(1, p.pace + change);
          const [from, to] = p.frames;
          p.frame = from + ((p.frame - from + dt * FPS * p.pace) % (to - from));
          apply(p);
          any = true;
          continue;
        }
        const step = reduced.matches ? Infinity : dt * FPS * SPEED;
        const to = target(p);
        p.frame = Math.abs(to - p.frame) <= step ? to : p.frame + Math.sign(to - p.frame) * step;
        apply(p);
        any = true;
      }
      if (any) gltf.scene.updateMatrixWorld(true);
    },
  };
}
