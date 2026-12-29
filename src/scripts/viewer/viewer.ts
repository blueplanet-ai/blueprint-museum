// The exhibit viewer: one Three.js scene with three modes.
//   Explore  - orbit the finished model; numbered hotspots fly the camera to a feature.
//   Inside   - pick a part to highlight it; the rest turns to glass (X-ray) or is sliced away (Cutaway).
//   Timeline - step through construction phases from the model's timeline.json.
// A fourth tab, History, covers the stage with pictures (see history.ts); the 3D scene rests meanwhile.
// Parts, hotspots and timeline objects are found by object name, as named in Blender.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader, type GLTF } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { addBayEnvironment } from './environments';
import { addShowroomEnvironment } from './showroom';
import { addStudioEnvironment } from './studio';
import { savedBackdrop, saveBackdrop, type Backdrop } from './sky';
import { softenSmoke } from './smoke';
import { createTimeline, type Timeline } from './timeline';
import { createMovingParts, type MovingPart } from './moving';
import { createCloseup, type Closeup } from './closeup';
import { createClockwork } from './clockwork';
import { createTerrain } from './terrain';

type Vec3 = [number, number, number];
export interface View { position: Vec3; target: Vec3 }
interface Section { axis?: 'x' | 'y' | 'z'; start?: number; camera?: { position: Vec3; target: Vec3 } }
export interface ViewerConfig {
  model: string; // URL of the GLB
  phoneModel?: string; // a copy with smaller textures, for touch screens
  assetBase: string; // URL of the model's asset folder, ending in /
  timeline: boolean;
  clockwork?: boolean; // a clock that runs, from clockwork.json (see clockwork.ts)
  environment: 'studio' | 'bay' | 'showroom';
  view?: View;
  // More than one thing to look at, one at a time: a rocket, and the lander it carried. Hotspots, parts,
  // tags and moving parts name the scene they belong to.
  scenes: { name: string; hide: string[]; view?: View; section?: Section; backdrop?: Backdrop }[];
  hide: string[];
  insideHide: string[];
  ground: string[]; // object-name prefixes the ground button hides, so the model can be seen from below
  groundLevel: number; // the height of the model's own ground
  terrain: string[]; // the ground objects with hills, which the camera also stays above
  groundColor?: string; // the outdoor ground of the studio environment, to match the model's own
  goldenStretch?: number; // studio environment: carry the Golden hour colors this many times higher, for a tall model
  tags: { label: string; object: string; at: Vec3; main?: boolean; scene?: string }[]; // words pinned to the model in Explore, such as Front and Back
  moving: MovingPart[]; // parts the visitor can move in Explore, such as doors (see moving.ts)
  section?: Section;
  parts: { name: string; note?: string; match: string[]; glass: string[]; view?: View; closeup?: Closeup; scene?: string }[];
  // marker: an optional point (an empty in Blender, or coordinates) to pin the numbered marker on, instead of
  // the center of the object's bounding box
  // view: the camera for this point; moves: moving parts to set while it is selected
  // arrow and figure: an arrow in the scene and a drawing under the text, both only while it is selected
  hotspots: { label: string; text: string; object: string; marker?: string | Vec3; view?: View; moves?: Record<string, string>; arrow?: { from: Vec3; to: Vec3 }; figure?: { file: string; alt: string }; scene?: string }[];
}
type Mode = 'explore' | 'inside' | 'timeline' | 'history';

const CAMERA_MOVE_SECONDS = 1.4;
const EYE_HEIGHT = 0.3; // the lowest the camera goes over a visible ground; closer, the lens would cut through it
const HILL_CLEARANCE = 1; // more over a slope
const HIGHLIGHT = new THREE.Color('#ff6a33');
const CUT_FACE = new THREE.Color('#ffd23f'); // cut faces: yellow, so they stand out from an orange model
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');

const startsWithAny = (name: string, prefixes: string[]) => prefixes.some(p => name.startsWith(p));

function ghostMaterial(tint = '#9ec5ff') {
  // Fresnel "glass": faces seen edge-on glow, faces seen head-on almost vanish.
  return new THREE.ShaderMaterial({
    uniforms: { color: { value: new THREE.Color(tint) }, opacity: { value: 0.35 } },
    vertexShader: /* glsl */ `
      varying vec3 vNormal;
      varying vec3 vView;
      #include <morphtarget_pars_vertex>
      void main() {
        #include <beginnormal_vertex>
        #include <morphnormal_vertex>
        #include <begin_vertex>
        #include <morphtarget_vertex>
        vec4 mv = modelViewMatrix * vec4(transformed, 1.0);
        vNormal = normalize(normalMatrix * objectNormal);
        vView = normalize(-mv.xyz);
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 color;
      uniform float opacity;
      varying vec3 vNormal;
      varying vec3 vView;
      void main() {
        float rim = 1.0 - abs(dot(normalize(vNormal), normalize(vView)));
        gl_FragColor = vec4(color, opacity * (0.06 + 0.94 * rim * rim));
      }`,
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
  });
}

/** A flat arrow, lying level in the scene. */
function flatArrow(from: THREE.Vector3, to: THREE.Vector3) {
  const length = from.distanceTo(to);
  const w = length * 0.045; // half the shaft's width
  const neck = length - w * 7;
  const shape = new THREE.Shape([[0, -w], [neck, -w], [neck, -w * 3.2], [length, 0], [neck, w * 3.2], [neck, w], [0, w]].map(([x, y]) => new THREE.Vector2(x, y)));
  const arrow = new THREE.Mesh(
    new THREE.ShapeGeometry(shape).rotateX(-Math.PI / 2),
    new THREE.MeshBasicMaterial({ color: '#c8421c', side: THREE.DoubleSide, toneMapped: false }),
  );
  arrow.position.copy(from);
  arrow.rotation.y = -Math.atan2(to.z - from.z, to.x - from.x);
  arrow.visible = false;
  return arrow;
}

export async function createViewer(root: HTMLElement, config: ViewerConfig) {
  const $ = <T extends HTMLElement = HTMLElement>(sel: string) => root.querySelector(sel) as T;
  const stage = $('[data-stage]');
  const status = $('[data-status]');
  const labelLayer = $('[data-labels]');

  // --- Renderer, camera, controls ---
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.localClippingEnabled = true;
  renderer.domElement.className = 'gl';
  stage.prepend(renderer.domElement);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, 1, 0.5, 4000);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;

  const resize = () => {
    const { width, height } = stage.getBoundingClientRect();
    renderer.setSize(width, height, false);
    camera.aspect = width / Math.max(height, 1);
    camera.updateProjectionMatrix();
  };
  new ResizeObserver(resize).observe(stage);
  resize();

  let env: {
    update?: (camera: THREE.Camera, dt?: number, target?: THREE.Vector3) => void;
    prepareModel?: (model: THREE.Object3D) => void;
    fitScene?: (box: THREE.Box3) => void;
    setShadows?: (on: boolean) => void;
    fadeSky?: () => void;
    widenShadows?: () => void;
    setGround: (show: boolean) => void;
    groundLevel: () => number | null; // the height of the backdrop's ground, or null while there is none (hidden by the button counts as there)
    setGlass?: (on: boolean) => void; // X-ray on or off
    fitShadows?: (half: number) => void;
    backdrops: Backdrop[];
    backdrop: Backdrop;
    setBackdrop: (name: Backdrop) => void;
  };
  if (config.environment === 'bay') {
    env = addBayEnvironment(scene, renderer);
  } else if (config.environment === 'showroom') {
    env = addShowroomEnvironment(scene, renderer);
  } else {
    env = addStudioEnvironment(scene, renderer, config.groundColor, config.goldenStretch);
  }

  // --- Model ---
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  // Phones and tablets have little texture memory: past it, iPhones draw textures black.
  const handheld = matchMedia('(pointer: coarse)').matches;
  const gltf: GLTF = await loader.loadAsync((handheld && config.phoneModel) || config.model, e => {
    if (e.total) status.textContent = `Loading the model… ${Math.round((e.loaded / e.total) * 100)}%`;
  });
  const smoke = softenSmoke(gltf.scene);
  scene.add(gltf.scene);
  env.prepareModel?.(gltf.scene);

  // The name Blender gave an object. The loader also names the extra nodes that compression adds
  // (after their mesh, which can be shared between objects), so read names from the file itself.
  const fileNodes = gltf.parser.json.nodes as { name?: string }[];
  const fileName = (o: THREE.Object3D) => {
    const index = gltf.parser.associations.get(o)?.nodes;
    return index === undefined ? '' : fileNodes[index].name ?? '';
  };
  const blenderName = (obj: THREE.Object3D) => {
    for (let o: THREE.Object3D | null = obj; o && o !== gltf.scene; o = o.parent) if (fileName(o)) return fileName(o);
    return '';
  };

  const meshes: THREE.Mesh[] = [];
  gltf.scene.traverse(o => {
    if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh);
  });
  const original = new Map(meshes.map(m => [m, m.material]));
  const nameOf = new Map(meshes.map(m => [m, blenderName(m)]));

  // Objects named in Blender, for hide lists: hiding a parent hides its meshes.
  const named: THREE.Object3D[] = [];
  gltf.scene.traverse(o => { if (fileName(o)) named.push(o); });

  const clockwork = config.clockwork ? await createClockwork({ root, gltf, assetBase: config.assetBase }) : null;

  const timeline: Timeline | null = config.timeline
    ? await createTimeline({ root, gltf, scene, assetBase: config.assetBase, moveCamera: (v, instant) => moveCamera(fitted(v), instant), setBackdrop: (name, onward) => {
      const fromSky = env.backdrop === 'sky';
      if (env.backdrops.includes(name)) env.setBackdrop(name);
      if (fromSky && onward && name === 'space') env.fadeSky?.(); // out of the air
      if (name === 'sky') env.widenShadows?.();
      storyGround = name === 'sky'; // the story brings its own sea or land
      env.setGround(groundShown && !storyGround);
    }, setClock: clockwork?.story })
    : null;

  const moving = createMovingParts({ root, gltf, parts: config.moving, onTravel: () => moveCamera(homeView()) });

  // --- Scenes ---
  // What is on show, in an exhibit with more than one thing to look at.
  let sceneIndex = 0;
  const current = () => config.scenes[sceneIndex] as ViewerConfig['scenes'][number] | undefined;
  const inScene = (item: { scene?: string }) => !item.scene || item.scene === current()?.name;
  /** The part of the current scene's guide that a mesh belongs to. Two scenes can group the same meshes differently. */
  const partCache = new Map<THREE.Mesh, number>();
  let partCacheScene = -1;
  const partOf = (m: THREE.Mesh) => {
    if (partCacheScene !== sceneIndex) { partCache.clear(); partCacheScene = sceneIndex; }
    let i = partCache.get(m);
    if (i === undefined) partCache.set(m, i = config.parts.findIndex(p => inScene(p) && startsWithAny(nameOf.get(m)!, p.match)));
    return i;
  };

  // --- The ground ---
  // While a ground is in sight, the camera stays above it. Hidden with the ground button (see setGround), or
  // where there is none (X-ray, a clock on its own in the studio), the model can be seen from every side.
  let groundShown = true;
  let storyGround = false; // a timeline phase with its own sea or land, instead of the backdrop's
  const groundParts: THREE.Object3D[] = [];
  for (const o of named) if (startsWithAny(o.name, config.ground)) o.traverse(c => groundParts.push(c));
  // Something that only stands on the ground and is also a part to look at (a launching rail) is no ground by itself.
  const partNames = config.parts.flatMap(p => p.match);
  const groundSurfaces = groundParts.filter(o => (o as THREE.Mesh).isMesh && !startsWithAny(blenderName(o), partNames));
  const backdropLevel = () => (storyGround ? null : env.groundLevel());
  /** Is there anything for the ground button to hide or show right now? */
  const groundHere = () => backdropLevel() !== null || groundParts.some(o => (o as THREE.Mesh).isMesh && shown(o));
  /** The height the camera has to stay above, or null when it may go anywhere. */
  function lockLevel() {
    if (!groundShown) return null;
    const own = groundSurfaces.some(shown) ? config.groundLevel : null;
    const backdrop = backdropLevel();
    return own === null ? backdrop : backdrop === null ? own : Math.max(own, backdrop);
  }
  // Hills rise above that level.
  const hills = groundSurfaces.filter(o => startsWithAny(blenderName(o), config.terrain)) as THREE.Mesh[];
  const heightOf = hills.length ? createTerrain(hills) : null;
  const hillHeight = (x: number, z: number) => (heightOf && hills.some(shown) ? heightOf(x, z) : -Infinity);
  /** The lowest the camera may be at this point. */
  const lowest = (level: number, p: THREE.Vector3) => Math.max(level + EYE_HEIGHT, hillHeight(p.x, p.z) + HILL_CLEARANCE);
  /** Turn a camera position up around its target, at the same distance, until it clears the ground. */
  function liftAbove(level: number, position: THREE.Vector3, target: THREE.Vector3) {
    target.y = Math.max(target.y, level);
    const distance = position.distanceTo(target);
    const out = new THREE.Vector3(position.x - target.x, 0, position.z - target.z);
    if (out.lengthSq() < 1e-6) out.set(0, 0, 1);
    out.normalize();
    // Turning up also brings it closer in, over other ground, so look again a few times.
    for (let i = 0; i < 4; i++) {
      const low = lowest(level, position);
      if (position.y >= low) return;
      const rise = Math.min(low - target.y, distance * 0.99);
      position.copy(target).addScaledVector(out, Math.sqrt(distance * distance - rise * rise));
      position.y = low;
    }
  }
  const liftedP = new THREE.Vector3();
  const liftedT = new THREE.Vector3();
  let lastLevel: number | null = null;
  let rising = false; // gliding up, after a ground appeared above the camera
  /** Before the controls' own update: how far down they may turn the camera. */
  function limitTurning() {
    controls.maxPolarAngle = Math.PI;
    if (move) { rising = false; return; }
    const level = lockLevel();
    // A ground can appear above the camera: shown again, or brought by a backdrop.
    if (level !== lastLevel) rising = level !== null && !reducedMotion.matches;
    lastLevel = level;
    if (level === null) return;
    const low = Math.min(lowest(level, camera.position), rising ? camera.position.y : Infinity);
    controls.maxPolarAngle = Math.acos(THREE.MathUtils.clamp((low - controls.target.y) / camera.position.distanceTo(controls.target), -1, 1));
  }
  /** After it: zooming out, sliding the view or turning toward a hill can bring the camera under the ground too. */
  function stayAbove(dt: number) {
    const level = move ? null : lockLevel();
    if (level === null) return;
    liftedP.copy(camera.position);
    liftedT.copy(controls.target);
    liftAbove(level, liftedP, liftedT);
    const off = liftedP.distanceTo(camera.position) + liftedT.distanceTo(controls.target);
    if (off < camera.position.distanceTo(controls.target) * 0.002) rising = false;
    if (off === 0) return;
    const step = rising ? 1 - Math.exp(-5 * dt) : 1;
    camera.position.lerp(liftedP, step);
    controls.target.lerp(liftedT, step);
    camera.lookAt(controls.target);
  }

  // --- Camera moves ---
  let move: null | { t: number; fromP: THREE.Vector3; fromT: THREE.Vector3; toP: THREE.Vector3; toT: THREE.Vector3 } = null;
  controls.addEventListener('start', () => { move = null; });

  const toVector = (v: Vec3 | THREE.Vector3) => (Array.isArray(v) ? new THREE.Vector3(...v) : v.clone());
  function moveCamera(view: { position: Vec3 | THREE.Vector3; target: Vec3 | THREE.Vector3 }, instant = reducedMotion.matches) {
    const toP = toVector(view.position);
    const toT = toVector(view.target);
    const level = lockLevel();
    if (level !== null) liftAbove(level, toP, toT);
    if (instant) {
      camera.position.copy(toP);
      controls.target.copy(toT);
      move = null;
    } else {
      move = { t: 0, fromP: camera.position.clone(), fromT: controls.target.clone(), toP, toT };
    }
  }

  const box = new THREE.Box3();
  const boxOf = (objects: THREE.Object3D[]) => {
    box.makeEmpty();
    // expandByObject refreshes only the object's own matrix, so bring its parents up to date first:
    // after the animation mixer moves a parent (the shuttle's Orbiter root), they are stale.
    for (const o of objects) { o.updateWorldMatrix(true, false); box.expandByObject(o); }
    return box.clone();
  };

  /** Fly to frame a box, keeping the current viewing direction. */
  function frame(b: THREE.Box3, margin = 1.4) {
    const center = b.getCenter(new THREE.Vector3());
    const radius = b.getBoundingSphere(new THREE.Sphere()).radius;
    const dist = (radius * margin) / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2));
    const dir = camera.position.clone().sub(controls.target).normalize();
    if (config.environment !== 'studio' && lockLevel() !== null && dir.y < 0.15) dir.y = 0.15;
    moveCamera({ position: center.clone().addScaledVector(dir.normalize(), dist), target: center });
  }

  // Starting view: the configured one, or the whole model.
  const shown = (o: THREE.Object3D) => {
    for (let p: THREE.Object3D | null = o; p; p = p.parent) if (!p.visible) return false;
    return true;
  };
  const visibleModel = () => meshes.filter(m => shown(m) && !startsWithAny(nameOf.get(m)!, config.insideHide));
  /** A saved view. On narrow (portrait) screens, step back so what it shows still fits. */
  const fitted = (view: View, back = 1): View => {
    const t = new THREE.Vector3(...view.target);
    const p = new THREE.Vector3(...view.position);
    const k = back * (camera.aspect < 1.2 ? Math.min(2.2, 1.2 / camera.aspect) : 1);
    return { position: t.clone().lerp(p, k).toArray() as Vec3, target: view.target };
  };
  /** On a phone the scene buttons sit above the model: a little more distance keeps its top clear of them. */
  const sceneSwitchOverModel = () => config.scenes.length > 1 && matchMedia('(max-width: 760px)').matches;
  const homeView = (): View => {
    const view = moving.travelView() ?? current()?.view ?? config.view;
    if (view) return fitted(view, sceneSwitchOverModel() ? 1.2 : 1);
    const b = boxOf(visibleModel());
    const c = b.getCenter(new THREE.Vector3());
    const r = b.getBoundingSphere(new THREE.Sphere()).radius;
    return { position: [c.x + r * 1.6, c.y + r * 0.7, c.z + r * 1.9], target: [c.x, c.y, c.z] };
  };
  controls.minDistance = 1;
  controls.maxDistance = boxOf(meshes).getBoundingSphere(new THREE.Sphere()).radius * 4;

  // --- Labels (hotspots, part names) ---
  // own: the meshes a label belongs to. If set, the label hides while other parts of the model
  // stand between it and the camera, so markers on the far side don't pile onto the near ones.
  type Label = { el: HTMLElement; at: () => THREE.Vector3 | null; own?: Set<THREE.Object3D>; hidden?: boolean };
  let labels: Label[] = [];
  const projected = new THREE.Vector3();
  const ray = new THREE.Raycaster();
  const toLabel = new THREE.Vector3();
  let lastOcclusionCheck = -Infinity;
  function setLabels(next: Label[]) {
    labels = next;
    labelLayer.replaceChildren(...next.map(l => l.el));
    lastOcclusionCheck = -Infinity;
  }
  function occluded(p: THREE.Vector3, own: Set<THREE.Object3D>) {
    const d = toLabel.subVectors(p, camera.position).length();
    ray.set(camera.position, toLabel.divideScalar(d));
    ray.far = d - 0.75; // a pinned marker sits on or just inside its part's skin
    return meshes.some(m => !own.has(m) && shown(m) && ray.intersectObject(m, false).length > 0);
  }
  function updateLabels() {
    const { width, height } = stage.getBoundingClientRect();
    const now = performance.now();
    const checkOcclusion = now - lastOcclusionCheck > 150; // a few times a second is enough
    if (checkOcclusion) lastOcclusionCheck = now;
    for (const label of labels) {
      const { el, at } = label;
      const p = at();
      if (!p) { el.style.display = 'none'; continue; }
      if (label.own && checkOcclusion) label.hidden = occluded(p, label.own);
      projected.copy(p).project(camera);
      const show = !label.hidden && projected.z < 1 && Math.abs(projected.x) < 1.05 && Math.abs(projected.y) < 1.05;
      el.style.display = show ? '' : 'none';
      if (show) el.style.transform = `translate(${(projected.x * 0.5 + 0.5) * width}px, ${(-projected.y * 0.5 + 0.5) * height}px)`;
    }
  }

  // --- Modes ---
  let mode: Mode = 'explore';
  const sceneHidden = new Set<THREE.Object3D>(); // to bring back, as the timeline only restores the objects it lists
  const finishedState = () => {
    sceneHidden.forEach(o => { o.visible = true; });
    sceneHidden.clear();
    timeline?.showFinished();
    for (const o of named) if (startsWithAny(o.name, config.hide)) o.visible = false;
    for (const o of named) if (o.visible && startsWithAny(o.name, current()?.hide ?? [])) {
      o.visible = false;
      sceneHidden.add(o);
    }
    moving.applyAll(); // keep the doors, arm and gear where the visitor left them
  };
  const restoreMaterials = () => { for (const m of meshes) m.material = original.get(m)!; };

  // Explore
  const hotspotObjects = config.hotspots.map(h => gltf.scene.getObjectByName(h.object) ?? null);
  const hotspotButtons = [...root.querySelectorAll<HTMLButtonElement>('[data-hotspot]')];
  const hotspotNote = $('[data-hotspot-note]');
  const arrows = config.hotspots.map(h => h.arrow && flatArrow(toVector(h.arrow.from), toVector(h.arrow.to)));
  for (const a of arrows) if (a) scene.add(a);
  // Numbered markers start hidden so the model can be seen clean; the Labels button (L) shows them
  // all. Picking a point from the list still shows that one marker.
  // Tags such as Front and Back show from the start, until the visitor turns the labels off. They
  // step aside while a point is selected, except one with an arrow, which is about direction.
  const markersButton = $('[data-markers]') as HTMLButtonElement | null;
  let markersShown = false;
  let tagsShown = true;
  let selectedHotspot = -1;
  let markerEls: HTMLElement[] = [];
  function applyMarkers() {
    labelLayer.classList.toggle('markers-off', !markersShown);
    labelLayer.classList.toggle('tags-off', selectedHotspot < 0 ? !tagsShown : !arrows[selectedHotspot]);
    arrows.forEach((a, j) => { if (a) a.visible = j === selectedHotspot; });
    markerEls.forEach((el, j) => el.classList.toggle('selected', j === selectedHotspot));
    markersButton?.setAttribute('aria-pressed', String(markersShown));
    markersButton?.setAttribute('aria-label', `${markersShown ? 'Hide' : 'Show'} the numbered labels (L)`);
  }
  function setMarkers(show: boolean) {
    markersShown = tagsShown = show;
    applyMarkers();
  }
  markersButton?.addEventListener('click', () => setMarkers(!markersShown));
  function selectHotspot(i: number) {
    selectedHotspot = i;
    applyMarkers();
    hotspotButtons.forEach((b, j) => b.setAttribute('aria-pressed', String(i === j)));
    const obj = hotspotObjects[i];
    if (hotspotNote) {
      hotspotNote.hidden = false;
      hotspotNote.querySelector('h3')!.textContent = config.hotspots[i].label;
      hotspotNote.querySelector('p')!.textContent = config.hotspots[i].text;
      const img = hotspotNote.querySelector('img')!;
      const { figure } = config.hotspots[i];
      img.hidden = !figure;
      if (figure) { img.src = config.assetBase + figure.file; img.alt = figure.alt; }
      // Open the note under its own button, and scroll the panel (not the page) if it is cut off.
      hotspotButtons[i].after(hotspotNote);
      const panel = hotspotNote.closest('.panel')!;
      const reveal = () => {
        const over = hotspotNote.getBoundingClientRect().bottom + 12 - panel.getBoundingClientRect().bottom;
        const room = hotspotButtons[i].getBoundingClientRect().top - 12 - panel.getBoundingClientRect().top;
        if (room < 0) panel.scrollTop += room;
        else if (over > 0) panel.scrollTop += Math.min(over, room);
      };
      reveal();
      if (figure && !img.complete) img.addEventListener('load', reveal, { once: true });
    }
    const { view, moves } = config.hotspots[i];
    moving.lend(moves);
    if (obj) needGround([obj]);
    if (view) moveCamera(fitted(view));
    else if (obj) frame(boxOf([obj]), 1.8);
  }
  function clearHotspot() {
    selectedHotspot = -1;
    applyMarkers();
    hotspotButtons.forEach(b => b.setAttribute('aria-pressed', 'false'));
    if (hotspotNote) hotspotNote.hidden = true;
    moving.giveBack();
  }
  hotspotButtons.forEach((b, i) => b.addEventListener('click', () => selectHotspot(i)));

  // A tag's point on its object, taken once while the parts are at rest, so it rides along later.
  const tagPoints = new Map<string, THREE.Vector3>();
  function tagPoint(t: ViewerConfig['tags'][number], obj: THREE.Object3D) {
    if (!tagPoints.has(t.label)) {
      obj.updateWorldMatrix(true, false);
      tagPoints.set(t.label, obj.worldToLocal(toVector(t.at)));
    }
    return tagPoints.get(t.label)!;
  }

  function enterExplore() {
    finishedState();
    restoreMaterials();
    markerEls = [];
    const tags = config.tags.filter(inScene).flatMap(t => {
      const obj = gltf.scene.getObjectByName(t.object);
      if (!obj) return [];
      const el = document.createElement('div');
      el.className = `tag pinned${t.main ? ' main' : ''}`;
      el.textContent = t.label;
      const local = tagPoint(t, obj);
      const p = new THREE.Vector3();
      return [{ el, at: () => obj.localToWorld(p.copy(local)) }];
    });
    setLabels([...tags, ...config.hotspots.flatMap((h, i) => {
      const obj = hotspotObjects[i];
      if (!obj || !inScene(h)) return [];
      const el = document.createElement('button');
      el.className = 'marker';
      markerEls[i] = el;
      el.textContent = String(config.hotspots.slice(0, i + 1).filter(inScene).length);
      el.setAttribute('aria-label', h.label);
      el.addEventListener('click', () => selectHotspot(i));
      const pin = typeof h.marker === 'string' ? gltf.scene.getObjectByName(h.marker) : undefined;
      if (pin) pin.updateWorldMatrix(true, false);
      const point = Array.isArray(h.marker) ? toVector(h.marker) : pin?.getWorldPosition(new THREE.Vector3());
      if (!point) return [{ el, at: () => boxOf([obj]).getCenter(new THREE.Vector3()) }];
      // A pinned marker sits on the part's surface, so it can hide while the model is in front of
      // it. (A box center can sit inside a neighbouring part, so those markers always show.)
      const own = new Set<THREE.Object3D>();
      obj.traverse(o => own.add(o));
      return [{ el, at: () => point, own }];
    })]);
    applyMarkers();
  }

  // Inside
  // Two styles: X-ray turns everything but the chosen part to glass; Section cuts the whole model
  // across its length and paints the cut faces, like an engineering cross-section drawing.
  const ghost = ghostMaterial();
  const partGlass = ghostMaterial('#ff9a6b'); // the chosen part's own shell, when it hides what is inside
  const cutPlane = new THREE.Plane();
  const capMaterial = new THREE.MeshBasicMaterial({
    color: CUT_FACE, side: THREE.BackSide, clippingPlanes: [cutPlane],
    polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1,
  });
  const mapMaterial = (mat: THREE.Material | THREE.Material[], fn: (m: THREE.Material) => THREE.Material) =>
    Array.isArray(mat) ? mat.map(fn) : fn(mat);
  const cache = new Map<string, THREE.Material | THREE.Material[]>();
  /** A copy of a mesh's material, highlighted and/or clipped, made once and reused. */
  const variant = (m: THREE.Mesh, highlighted: boolean, clipped: boolean) => {
    const key = `${m.uuid}:${highlighted}:${clipped}`;
    if (!cache.has(key)) cache.set(key, mapMaterial(original.get(m)!, src => {
      const c = src.clone() as THREE.MeshStandardMaterial;
      if (highlighted && 'emissive' in c) { c.emissive = HIGHLIGHT.clone(); c.emissiveIntensity = 0.45; }
      if (clipped) { c.clippingPlanes = [cutPlane]; c.side = THREE.FrontSide; } // back faces show as the cut face
      return c;
    }));
    return cache.get(key)!;
  };
  // Cut faces: each mesh's back faces, seen through the cut, drawn flat in one color.
  const caps = meshes.map(m => {
    const cap = new THREE.Mesh(m.geometry, capMaterial);
    cap.visible = false;
    cap.userData.cutFace = true;
    cap.morphTargetInfluences = m.morphTargetInfluences; // bends with its mesh (a warped wing)
    cap.raycast = () => {};
    m.add(cap);
    return cap;
  });

  const closeup = createCloseup($('[data-closeup]'));
  let part = config.parts.findIndex(inScene);
  const section = () => current()?.section ?? config.section;
  let style: 'xray' | 'section' = 'xray';
  const partButtons = [...root.querySelectorAll<HTMLButtonElement>('[data-part]')];
  const opacityInput = $<HTMLInputElement>('[data-opacity]');
  const cutInput = $<HTMLInputElement>('[data-cut]');
  const styleButtons = [...root.querySelectorAll<HTMLButtonElement>('[data-style]')];

  // The section moves along the model's length: the exhibit's axis, else its longer horizontal axis.
  let axis: 'x' | 'y' | 'z' = 'x';
  let cutRange: [number, number] = [0, 1];
  let cutAt = 0;
  const startCut = () => { if (cutInput) cutInput.value = String(Math.round((section()?.start ?? 0.5) * 100)); };
  startCut();
  function setupCut() {
    const b = boxOf(meshes.filter(m => partOf(m) >= 0 && shown(m)));
    if (b.isEmpty()) return;
    const size = b.getSize(new THREE.Vector3());
    axis = section()?.axis ?? (size.x >= size.z ? 'x' : 'z');
    // Keep a little of the model at each end of the slider.
    const pad = (b.max[axis] - b.min[axis]) * 0.02;
    cutRange = [b.min[axis] + pad, b.max[axis] - pad];
  }
  /** Where the camera looks at the cut face from, for a cut at `at` along the axis. */
  function sectionView(at: number) {
    const anchor = new THREE.Vector3();
    anchor[axis] = at;
    const camera = section()?.camera;
    if (camera) {
      return {
        position: anchor.clone().add(new THREE.Vector3(...camera.position)),
        target: anchor.clone().add(new THREE.Vector3(...camera.target)),
      };
    }
    const b = boxOf(meshes.filter(m => partOf(m) >= 0 && shown(m)));
    const c = b.getCenter(new THREE.Vector3());
    const size = b.getSize(new THREE.Vector3());
    const across = axis === 'x' ? 'z' : 'x';
    const r = Math.max(size[across], size.y * 0.5);
    const target = new THREE.Vector3().copy(c);
    target[axis] = at;
    const position = target.clone();
    position[axis] += r * 1.6;
    position[across] += r * 0.9;
    position.y += r * 0.5;
    return { position, target };
  }
  function applyCut(followCamera = false) {
    const t = Number(cutInput?.value ?? 50) / 100;
    const next = THREE.MathUtils.lerp(cutRange[0], cutRange[1], t);
    // Keep everything up to the cut; the camera looks back at the cut face from the removed side.
    const normal = new THREE.Vector3();
    normal[axis] = -1;
    cutPlane.set(normal, next);
    if (followCamera) {
      const delta = new THREE.Vector3();
      delta[axis] = next - cutAt;
      camera.position.add(delta);
      controls.target.add(delta);
    }
    cutAt = next;
  }

  function applyInside() {
    const cut = style === 'section';
    meshes.forEach((m, i) => {
      const inPart = partOf(m) === part;
      const glass = inPart && startsWithAny(nameOf.get(m)!, config.parts[part].glass);
      m.material = cut ? variant(m, inPart, true) : glass ? partGlass : inPart ? variant(m, true, false) : ghost;
      m.renderOrder = inPart && !glass ? 0 : 1;
      caps[i].visible = cut;
    });
    ghost.uniforms.opacity.value = Number(opacityInput?.value ?? 35) / 100;
    partButtons.forEach((b, j) => b.setAttribute('aria-pressed', String(j === part)));
    styleButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.style === style)));
    root.querySelectorAll<HTMLElement>('[data-style-control]').forEach(el => { el.hidden = el.dataset.styleControl !== style; });
  }

  function selectPart(i: number, fly = true) {
    part = i;
    applyInside();
    closeup.show(config.parts[i].closeup);
    const objs = meshes.filter(m => partOf(m) === i && shown(m));
    const p = config.parts[i];
    needGround(objs);
    if (fly && style === 'xray' && p.view) { moving.recall(); moveCamera(fitted(p.view)); }
    else if (fly && style === 'xray' && objs.length) frame(boxOf(objs), 1.2);
    const el = document.createElement('div');
    el.className = 'tag';
    el.textContent = p.name;
    const objsBox = objs.length ? boxOf(objs) : null;
    const top = objsBox ? new THREE.Vector3(objsBox.getCenter(new THREE.Vector3()).x, objsBox.max.y, objsBox.getCenter(new THREE.Vector3()).z) : null;
    // In Section view the label would float away from the cut, so it shows only in X-ray.
    setLabels(top && style === 'xray' ? [{ el, at: () => top }] : []);
  }
  function setStyle(next: typeof style) {
    style = next;
    // Glass glows against the light, so X-ray plays in the dark studio.
    env.setBackdrop(next === 'xray' ? 'studio' : backdrop);
    env.setGlass?.(next === 'xray');
    selectPart(part, false);
    if (next === 'section') {
      applyCut();
      moveCamera(sectionView(cutAt));
    } else {
      setLabels([]);
      selectPart(part, true);
    }
  }
  partButtons.forEach((b, i) => b.addEventListener('click', () => selectPart(i)));
  styleButtons.forEach(b => b.addEventListener('click', () => setStyle(b.dataset.style as typeof style)));
  opacityInput?.addEventListener('input', applyInside);
  cutInput?.addEventListener('input', () => applyCut(true));

  const insideHidden = new Set<THREE.Object3D>(); // to bring back, for exhibits with no timeline to do it
  function enterInside() {
    finishedState();
    for (const o of named) if (o.visible && startsWithAny(o.name, config.insideHide)) {
      o.visible = false;
      insideHidden.add(o);
    }
    setupCut();
    applyCut();
    setStyle(style);
  }
  function leaveInside() {
    insideHidden.forEach(o => { o.visible = true; });
    insideHidden.clear();
    caps.forEach(c => { c.visible = false; });
    closeup.show(undefined);
  }

  // Mode switching
  const tabs = [...root.querySelectorAll<HTMLButtonElement>('[role="tab"][data-mode]')];
  const panels = [...root.querySelectorAll<HTMLElement>('[data-panel]')];
  function setMode(next: Mode) {
    const toured = mode === 'timeline' && next !== 'timeline';
    if (mode === 'timeline' && next !== 'timeline') { timeline?.stop(); clockwork?.now(); }
    const wasInside = mode === 'inside' && next !== 'inside';
    if (wasInside) leaveInside();
    if (mode === 'explore' && next !== 'explore') clearHotspot();
    env.setBackdrop(backdrop); // the timeline and X-ray may have changed it
    storyGround = false;
    env.setGround(groundShown);
    env.setGlass?.(false);
    mode = next;
    env.setShadows?.(next !== 'inside');
    tabs.forEach(t => t.setAttribute('aria-selected', String(t.dataset.mode === next)));
    panels.forEach(p => { p.hidden = p.dataset.panel !== next; });
    if (markersButton) markersButton.hidden = next !== 'explore';
    if (sceneSwitch) sceneSwitch.hidden = next === 'timeline' || next === 'history';
    if (next === 'explore') enterExplore();
    if (next === 'inside') enterInside();
    if (next === 'timeline' && timeline) {
      // The timeline sets its own scenes (a launch pad, orbit), so it plays in the studio.
      if (config.environment === 'studio') env.setBackdrop('studio');
      restoreMaterials();
      setLabels([]);
      timeline.start(setLabels);
    }
    // The timeline travels through every scene, so come back to the one that was on show.
    if (toured && config.scenes.length) showScene(sceneIndex);
    // It also flies far from the finished model (up to orbit), so bring the camera back. Inside does so itself.
    else if (toured && next !== 'inside') moveCamera(homeView());
    // Inside looks at parts up close, where the finished model's walls would shut the camera in.
    else if (wasInside && next === 'explore') moveCamera(homeView());
  }
  tabs.forEach(t => t.addEventListener('click', () => setMode(t.dataset.mode as Mode)));

  // Switching between the exhibit's scenes. Each has its own points, parts, camera and, for the Moon, sky.
  const sceneSwitch = $('[data-scenes]') as HTMLElement | null;
  const sceneButtons = [...root.querySelectorAll<HTMLButtonElement>('[data-scene]')];
  const listed = (b: HTMLElement, show: boolean) => { b.closest('li')!.hidden = !show; };
  function showScene(i: number, instant?: boolean) {
    if (mode === 'explore') clearHotspot();
    sceneIndex = i;
    const s = config.scenes[i];
    sceneButtons.forEach((b, j) => b.setAttribute('aria-pressed', String(i === j)));
    root.querySelectorAll('[data-scene-name]').forEach(el => { el.textContent = s.name; });
    hotspotButtons.forEach((b, j) => listed(b, inScene(config.hotspots[j])));
    partButtons.forEach((b, j) => listed(b, inScene(config.parts[j])));
    moving.setScene(s.name);
    part = config.parts.findIndex(inScene);
    startCut();
    // The sky that belongs to a scene is offered with it, and gives way to the visitor's own pick elsewhere.
    backdropButtons.forEach(b => { if (b.dataset.backdrop === 'space') b.hidden = !s.backdrop; });
    setBackdrop(s.backdrop ?? earthly, false);
    finishedState();
    const b = boxOf(visibleModel().filter(m => !startsWithAny(nameOf.get(m)!, config.ground)));
    const size = b.getSize(new THREE.Vector3());
    env.fitShadows?.(THREE.MathUtils.clamp(Math.max(size.x, size.y * 0.4, size.z) * 1.1, 8, 40));
    env.fitScene?.(boxOf(visibleModel()));
    if (mode === 'inside') enterInside();
    else { enterExplore(); moveCamera(homeView(), instant); }
  }
  sceneButtons.forEach((b, i) => b.addEventListener('click', () => { if (i !== sceneIndex) showScene(i); }));

  function goHome() {
    if (mode === 'explore') clearHotspot();
    moveCamera(homeView());
  }
  $('[data-reset]')?.addEventListener('click', goHome);

  // Ground button: moving the ground to another layer hides it (and its shadow) from the camera
  // without touching its visibility, which the timeline and the modes manage.
  const GROUND_OFF = 2;
  const groundButton = $('[data-ground]') as HTMLButtonElement | null;
  function setGround(show: boolean) {
    groundShown = show;
    for (const o of groundParts) o.layers.set(show ? 0 : GROUND_OFF);
    env.setGround(show && !storyGround);
    groundButton?.setAttribute('aria-pressed', String(show));
    groundButton?.setAttribute('aria-label', `${show ? 'Hide' : 'Show'} the ground (G)`);
    groundButton?.setAttribute('data-tip', show ? 'Ground: hide it to see underneath' : 'Ground: show it again');
  }
  /** Bring the ground back when what was picked is part of it, such as a launching rail. */
  function needGround(objects: THREE.Object3D[]) {
    if (!groundShown && objects.some(o => groundParts.includes(o))) setGround(true);
  }
  groundButton?.addEventListener('click', () => setGround(!groundShown));
  /** Dim the button where there is no ground, such as in X-ray. */
  function showGroundButton() {
    const off = !groundHere();
    if (groundButton && groundButton.disabled !== off) groundButton.disabled = off;
  }

  // Backdrop buttons: each model starts in its own look; once a visitor picks a backdrop, it is
  // remembered and used on every exhibit that offers it.
  const backdropButtons = [...root.querySelectorAll<HTMLButtonElement>('[data-backdrop]')];
  let backdrop = env.backdrop;
  let earthly = env.backdrop; // the last one picked that isn't tied to a scene
  function setBackdrop(name: Backdrop, save = true) {
    backdrop = name;
    env.setBackdrop(name);
    backdropButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.backdrop === name)));
    if (name !== 'space') earthly = name;
    if (save && name !== 'space') saveBackdrop(name);
  }
  const saved = savedBackdrop();
  setBackdrop(saved && env.backdrops.includes(saved) ? saved : env.backdrop, false);
  backdropButtons.forEach(b => b.addEventListener('click', () => setBackdrop(b.dataset.backdrop as Backdrop)));
  // Full screen. Where the browser has none for a page's own elements (iPhone), the viewer
  // covers the page instead.
  const shell = $('[data-viewer-shell]');
  const fullscreenButton = $('[data-fullscreen]');
  const isFull = () => document.fullscreenElement === shell || shell.classList.contains('filled');
  const showFull = () => {
    const label = isFull() ? 'Exit full screen' : 'Full screen';
    fullscreenButton?.setAttribute('aria-label', label);
    fullscreenButton?.setAttribute('title', label);
  };
  function setFilled(on: boolean) {
    shell.classList.toggle('filled', on);
    document.documentElement.classList.toggle('viewer-filled', on);
    showFull();
  }
  fullscreenButton?.addEventListener('click', () => {
    if (document.fullscreenElement) document.exitFullscreen();
    else if (shell.classList.contains('filled')) setFilled(false);
    else if (document.fullscreenEnabled && shell.requestFullscreen) shell.requestFullscreen().catch(() => setFilled(true));
    else setFilled(true);
  });
  document.addEventListener('fullscreenchange', showFull);
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && shell.classList.contains('filled')) setFilled(false); });

  // --- On-screen and keyboard navigation (for a mouse without a wheel or touchpad gestures) ---
  const hint = $('[data-hint]');
  const touch = matchMedia('(hover: none) and (pointer: coarse)');
  const modeButtons = [...root.querySelectorAll<HTMLButtonElement>('[data-nav-mode]')];
  function setNavMode(next: 'rotate' | 'pan') {
    const pan = next === 'pan';
    controls.mouseButtons.LEFT = pan ? THREE.MOUSE.PAN : THREE.MOUSE.ROTATE;
    controls.mouseButtons.RIGHT = pan ? THREE.MOUSE.ROTATE : THREE.MOUSE.PAN;
    controls.touches.ONE = pan ? THREE.TOUCH.PAN : THREE.TOUCH.ROTATE;
    controls.touches.TWO = pan ? THREE.TOUCH.DOLLY_ROTATE : THREE.TOUCH.DOLLY_PAN;
    modeButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.navMode === next)));
    if (hint) hint.textContent = touch.matches
      ? pan ? 'Drag to slide · Pinch to zoom' : 'Drag to turn · Pinch to zoom'
      : pan ? 'Drag to slide · Scroll or pinch to zoom · Right-drag to turn'
      : 'Drag to turn · Scroll or pinch to zoom · Right-drag to pan';
  }
  modeButtons.forEach(b => b.addEventListener('click', () => setNavMode(b.dataset.navMode as 'rotate' | 'pan')));
  setNavMode('rotate');

  const offset = new THREE.Vector3();
  /** Move the camera toward (factor < 1) or away from (factor > 1) what it looks at. */
  function zoomBy(factor: number) {
    move = null;
    offset.copy(camera.position).sub(controls.target);
    const dist = THREE.MathUtils.clamp(offset.length() * factor, controls.minDistance, controls.maxDistance);
    camera.position.copy(controls.target).addScaledVector(offset.normalize(), dist);
  }
  const spherical = new THREE.Spherical();
  /** Turn the camera around what it looks at, in radians. */
  function orbitBy(dTheta: number, dPhi: number) {
    move = null;
    offset.copy(camera.position).sub(controls.target);
    spherical.setFromVector3(offset);
    spherical.theta += dTheta;
    spherical.phi = THREE.MathUtils.clamp(spherical.phi + dPhi, Math.max(0.01, controls.minPolarAngle), Math.min(Math.PI - 0.01, controls.maxPolarAngle));
    camera.position.copy(controls.target).add(offset.setFromSpherical(spherical));
  }
  const right = new THREE.Vector3();
  const up = new THREE.Vector3();
  /** Slide the camera and what it looks at, by fractions of the viewing distance. */
  function panBy(dx: number, dy: number) {
    move = null;
    const dist = camera.position.distanceTo(controls.target);
    right.setFromMatrixColumn(camera.matrix, 0).multiplyScalar(dx * dist);
    up.setFromMatrixColumn(camera.matrix, 1).multiplyScalar(dy * dist);
    camera.position.add(right).add(up);
    controls.target.add(right).add(up);
  }

  // Zoom buttons: a click is one step; holding keeps zooming until release.
  const ZOOM_STEP = 0.8;
  let zoomHold: { dir: number; delay: number } | null = null;
  const stopZoom = () => { zoomHold = null; };
  root.querySelectorAll<HTMLButtonElement>('[data-zoom]').forEach(b => {
    const dir = b.dataset.zoom === 'in' ? -1 : 1;
    b.addEventListener('pointerdown', e => {
      if (e.button !== 0) return;
      b.setPointerCapture(e.pointerId);
      zoomBy(dir < 0 ? ZOOM_STEP : 1 / ZOOM_STEP);
      zoomHold = { dir, delay: 0.35 };
    });
    ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(t => b.addEventListener(t, stopZoom));
    // Enter or Space on the focused button (a pointer click is already handled on pointerdown).
    b.addEventListener('click', e => { if (e.detail === 0) zoomBy(dir < 0 ? ZOOM_STEP : 1 / ZOOM_STEP); });
  });

  // Keys work while the model or one of its buttons has focus, so the page still scrolls normally.
  renderer.domElement.tabIndex = 0;
  renderer.domElement.setAttribute('role', 'img');
  renderer.domElement.setAttribute('aria-label', 'Interactive 3D model. Arrow keys turn it, Shift with arrow keys slides it, plus and minus zoom, H returns to the starting view.');
  const TURN = THREE.MathUtils.degToRad(5);
  const SLIDE = 0.04;
  stage.addEventListener('keydown', e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const arrows: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };
    const a = arrows[e.key];
    if (a) {
      if (e.shiftKey) panBy(-a[0] * SLIDE, -a[1] * SLIDE);
      else orbitBy(-a[0] * TURN, -a[1] * TURN);
    } else if (e.key === '+' || e.key === '=') zoomBy(0.9);
    else if (e.key === '-' || e.key === '_') zoomBy(1 / 0.9);
    else if (e.key === 'r' || e.key === 'R') setNavMode('rotate');
    else if (e.key === 'p' || e.key === 'P') setNavMode('pan');
    else if (e.key === 'h' || e.key === 'H') goHome();
    else if ((e.key === 'g' || e.key === 'G') && groundHere()) setGround(!groundShown);
    else if ((e.key === 'l' || e.key === 'L') && markersButton && mode === 'explore') setMarkers(!markersShown);
    else return;
    e.preventDefault();
  });

  // --- Start ---
  enterExplore();
  env.fitScene?.(boxOf(visibleModel()));
  moveCamera(homeView(), true);
  if (config.scenes.length) showScene(0, true);
  status.hidden = true;
  root.querySelector('.poster')?.remove();
  // A visitor can open another tab while the model loads, where the page has a History tab.
  const opened = tabs.find(t => t.getAttribute('aria-selected') === 'true')?.dataset.mode as Mode | undefined;
  if (opened && opened !== mode) setMode(opened);

  // Only draw while the viewer is on screen.
  let onScreen = true;
  new IntersectionObserver(([e]) => { onScreen = e.isIntersecting; }).observe(stage);

  const timer = new THREE.Timer();
  renderer.setAnimationLoop(time => {
    timer.update(time);
    const dt = Math.min(timer.getDelta(), 0.1); // don't jump ahead after a background tab
    clockwork?.tick(dt); // also out of sight, so bells that are ringing finish
    if (!onScreen || mode === 'history') return;
    if (mode === 'timeline') timeline?.tick(dt);
    else moving.tick(dt);
    if (zoomHold) {
      zoomHold.delay -= dt;
      if (zoomHold.delay <= 0) zoomBy(Math.exp(zoomHold.dir * 1.4 * dt));
    }
    if (move) {
      move.t = Math.min(1, move.t + dt / CAMERA_MOVE_SECONDS);
      const e = move.t * move.t * (3 - 2 * move.t);
      camera.position.lerpVectors(move.fromP, move.toP, e);
      controls.target.lerpVectors(move.fromT, move.toT, e);
      if (move.t === 1) move = null;
    }
    limitTurning();
    controls.update();
    stayAbove(dt);
    showGroundButton();
    smoke?.update();
    env.update?.(camera, dt, controls.target);
    updateLabels();
    renderer.render(scene, camera);
  });
}
