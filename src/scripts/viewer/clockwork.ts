// A clock that runs: wheels, pendulum, hammers and hands, posed from one number, the time of day.
//
// The model's clockwork.json (written by its build script from the real tooth counts) lists how far each
// turning part goes for one unit of the train that drives it:
//   going    one unit is an hour; the escapement lets the train move a step at every beat
//   strike   one unit is one blow of the hour bell
//   quarter  one unit is one step of the chimes: four notes and a rest make a change of five
// Between hours the two striking trains stand still, with the next hammer already lifted, as the real clock's do.
//
// Bell sounds are made here, from the notes and overtones of each bell; nothing plays until the visitor asks.
import * as THREE from 'three';
import type { GLTF } from 'three/addons/loaders/GLTFLoader.js';

type Lift = [node: string, degrees: number];
interface Works {
  beat: number; // seconds
  spin: { node: string; by: Train; turns: number; axis: [number, number, number] }[];
  pendulum: { node: string; swing: number; arms: [string, string] };
  hour: { every: number; lever: Lift; hammer: Lift };
  quarters: {
    step: number; // seconds between notes
    lead: number; // the fourth quarter starts this many seconds before the hour
    changes: string[];
    bells: { levers: string[]; hammers: string[] }[];
    lever: number;
    hammer: number;
  };
}
type Train = 'going' | 'strike' | 'quarter';

const HOUR = 3600;
const DAY = 24 * HOUR;
const FAST = 60;
const SETTLE = 1.2; // seconds the hands take to move to another time
const REST = 0.05; // how far short of a blow the hour train waits
const PAUSE = 0.3; // how far short of a note the chimes wait
const BELLS = '1236'; // the quarter bells' numbers, smallest first, as in the designer's table of chimes

const smooth = (x: number) => { const t = THREE.MathUtils.clamp(x, 0, 1); return t * t * (3 - 2 * t); };
const mod = (a: number, n: number) => ((a % n) + n) % n;
const blowsAt = (hour: number) => mod(hour + 11, 12) + 1;

/** Seconds since 1970 as a clock in London counts them (GMT in winter, an hour more in summer). */
let ahead = 0; // how far London's clocks are ahead of GMT, looked up once a minute
let lookedUp = -Infinity;
function londonTime() {
  const now = Date.now();
  if (Math.abs(now - lookedUp) > 60_000) {
    lookedUp = now;
    const parts = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric' }).formatToParts(now);
    const get = (type: string) => Number(parts.find(p => p.type === type)!.value);
    ahead = Date.UTC(get('year'), get('month') - 1, get('day'), get('hour'), get('minute')) - Math.floor(now / 60_000) * 60_000;
  }
  return (now + ahead) / 1000;
}

export async function createClockwork(o: { root: HTMLElement; gltf: GLTF; assetBase: string }) {
  const { root, gltf } = o;
  const works: Works = await fetch(`${o.assetBase}clockwork.json`).then(r => {
    if (!r.ok) throw new Error(`clockwork.json: HTTP ${r.status}`);
    return r.json();
  });
  const { beat, hour, quarters } = works;

  // --- Parts ---
  const part = (name: string, axis = new THREE.Vector3(0, 0, 1)) => {
    const node = gltf.scene.getObjectByName(name);
    if (!node) throw new Error(`clockwork.json: no object "${name}" in the model`);
    const rest = node.quaternion.clone();
    const turn = new THREE.Quaternion();
    return (radians: number) => { node.quaternion.copy(rest).multiply(turn.setFromAxisAngle(axis, radians)); };
  };
  const wheels = works.spin.map(s => ({ ...s, set: part(s.node, new THREE.Vector3(...s.axis)) }));
  const pendulum = part(works.pendulum.node);
  const [rightArm, leftArm] = works.pendulum.arms.map(name => part(name));
  const rad = THREE.MathUtils.degToRad;
  const lifts = (l: Lift) => { const set = part(l[0]); return (up: number) => set(rad(l[1]) * up); };
  const hourLever = lifts(hour.lever);
  const hourHammer = lifts(hour.hammer);

  // The chime barrel plays the five changes three times in a turn. Each bell has two hammers, which take turns.
  const CYCLE = quarters.changes.length * 5;
  const TURN = CYCLE * 3;
  const chimes = quarters.bells.flatMap((b, i) => {
    const places: number[] = [];
    for (let step = 0; step < TURN; step++) if (bellAt(step) === i) places.push(step);
    return b.hammers.map((hammer, k) => {
      const own = places.filter((_, j) => j % 2 === k);
      const lever = part(b.levers[k]);
      const head = part(hammer);
      return { own, set: (up: number) => { lever(rad(quarters.lever) * up); head(rad(quarters.hammer) * up); } };
    });
  });
  /** Which quarter bell sounds at a step of the chimes, or -1 in the rest after each change. */
  function bellAt(step: number) {
    const at = mod(step, CYCLE);
    return at % 5 === 4 ? -1 : BELLS.indexOf(quarters.changes[Math.floor(at / 5)][at % 5]);
  }

  // --- The three trains, each as a function of the time ---
  /** Hours, moving a step at each beat. */
  function going(t: number, steady: boolean) {
    if (steady) return t / HOUR;
    const n = Math.floor(t / beat);
    return ((n - 1 + smooth((t / beat - n) * beat / 0.28)) * beat) / HOUR;
  }
  /** Blows of the hour bell since 1970. A blow falls as this passes a whole number. */
  function strike(t: number) {
    const h = Math.floor(t / HOUR + (REST * hour.every) / HOUR);
    const day = Math.floor(h / 24);
    let before = day * 156;
    for (let i = day * 24; i < h; i++) before += blowsAt(i);
    return before + Math.min((t - h * HOUR) / hour.every, blowsAt(h) - REST);
  }
  /** Steps of the chimes. A bell sounds as this passes a whole number, unless that is a rest. */
  function quarter(t: number) {
    const early = PAUSE * quarters.step;
    const h = Math.floor((t + early) / HOUR);
    const past = t - h * HOUR;
    let steps = h * 50 - PAUSE;
    let changes = 0;
    for (let q = 1; q <= 4; q++) {
      const start = q * (HOUR / 4) - (q === 4 ? quarters.lead : 0);
      if (past >= start - early) steps = h * 50 + changes * 5 + Math.min((past - start) / quarters.step, q * 5 - PAUSE);
      changes += q;
    }
    return steps;
  }

  function pose(t: number, swing: number, steady: boolean) {
    const at = { going: going(t, steady), strike: strike(t), quarter: quarter(t) };
    for (const w of wheels) w.set(((at[w.by] * w.turns) % 1) * 2 * Math.PI);

    // The pendulum meets each gravity arm half way out, lifts it off the escape wheel's leg, and carries it
    // back a little lower than it found it. That small drop is the push that keeps it swinging.
    const { swing: wide } = works.pendulum;
    const met = wide / 2;
    const drop = 0.6;
    const angle = (s: number) => wide * Math.sin((Math.PI / beat) * (s + beat / 6));
    const now = mod(swing, 2 * beat);
    pendulum(rad(angle(now)));
    const arm = (s: number) => { // s: seconds since this arm was met
      const a = angle(s) - met;
      if (s < beat && a > -drop) return a;
      return s < beat ? -drop : -drop * (1 - smooth((s - beat) / 0.28));
    };
    rightArm(rad(arm(now)));
    leftArm(-rad(arm(mod(now - beat, 2 * beat))));

    const f = mod(at.strike, 1);
    const up = f > 0.96 ? (1 - f) / 0.04 : smooth((f - 0.15) / 0.7);
    hourLever(up);
    hourHammer(up);
    for (const c of chimes) {
      const wait = Math.min(...c.own.map(p => mod(p - at.quarter, TURN)));
      c.set(wait < 0.12 ? wait / 0.12 : 1 - smooth((wait - 0.12) / 1.5));
    }
    return at;
  }

  // --- Sound ---
  let audio: AudioContext | null = null;
  let out: GainNode | null = null;
  let sound = false;
  // Overtones of an English bell, against its strike note: [pitch, loudness, share of the ring's length]
  const OVERTONES = [[0.5, 0.5, 1], [1, 0.75, 0.55], [1.19, 0.6, 0.5], [1.5, 0.28, 0.3], [2, 0.8, 0.28], [2.52, 0.3, 0.16], [3.01, 0.34, 0.13], [4.05, 0.22, 0.08], [5.3, 0.12, 0.05]];
  const NOTES = [415.3, 370, 329.6, 246.9]; // G sharp, F sharp, E and B; Big Ben is the E below
  function ring(note: number, seconds: number, loud: number) {
    if (!audio || !out) return;
    const t = audio.currentTime + 0.01;
    for (const [pitch, level, share] of OVERTONES) {
      for (const beatOff of [0, 0.35]) { // two voices a hair apart give a bell its slow throb
        const tone = audio.createOscillator();
        const gain = audio.createGain();
        tone.frequency.value = note * pitch + beatOff * pitch;
        const length = seconds * share;
        gain.gain.setValueAtTime(0, t);
        gain.gain.linearRampToValueAtTime(loud * level * 0.09, t + 0.004);
        gain.gain.exponentialRampToValueAtTime(1e-4, t + length);
        tone.connect(gain).connect(out);
        tone.start(t);
        tone.stop(t + length);
      }
    }
  }
  const soundButton = root.querySelector<HTMLButtonElement>('[data-clock-sound]');
  function setSound(on: boolean) {
    sound = on;
    if (on && !audio) {
      audio = new AudioContext();
      out = audio.createGain();
      const limit = audio.createDynamicsCompressor();
      out.connect(limit).connect(audio.destination);
    }
    if (audio && out) {
      if (on) audio.resume();
      out.gain.setTargetAtTime(on ? 0.9 : 0, audio.currentTime, 0.05);
    }
    soundButton?.setAttribute('aria-pressed', String(on));
    soundButton?.setAttribute('title', `Bell sounds: ${on ? 'on' : 'off'}`);
  }
  soundButton?.addEventListener('click', () => setSound(!sound));

  // --- Which time it shows ---
  type Show = { kind: 'now' | 'fast' | 'ring' | 'story'; label: string; which?: 'quarter' | 'hour'; until?: number; speed: number };
  let show: Show = { kind: 'now', label: 'London time', speed: 1 };
  let time = londonTime(); // what the clock shows
  let goal = time; // where it is heading, while the hands move there
  let slide = 0; // seconds of that move left
  let from = time;
  let swing = time; // the pendulum's own time: it keeps its pace when the clock runs fast
  let last = { strike: Math.floor(strike(time)), quarter: Math.floor(quarter(time)) };

  const label = root.querySelector<HTMLElement>('[data-clock-label]');
  const digits = root.querySelector<HTMLElement>('[data-clock-time]');
  const runButtons = [...root.querySelectorAll<HTMLButtonElement>('[data-clock-run]')];
  const ringButtons = [...root.querySelectorAll<HTMLButtonElement>('[data-clock-ring]')];
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');

  function change(next: Show, to: number) {
    show = next;
    from = time;
    goal = to;
    slide = reduced.matches || Math.abs(to - time) < 1 ? 0 : SETTLE;
    if (!slide) time = to;
    if (label) label.textContent = next.label;
    runButtons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.clockRun === next.kind)));
    ringButtons.forEach(b => b.setAttribute('aria-pressed', String(next.kind === 'ring' && b.dataset.clockRing === next.which)));
  }
  const now = () => change({ kind: 'now', label: 'London time', speed: 1 }, londonTime());
  runButtons.forEach(b => b.addEventListener('click', () => {
    if (b.dataset.clockRun === 'fast') change({ kind: 'fast', label: 'Running fast', speed: FAST }, time);
    else now();
  }));
  /** Jump to just before the bells next ring, let them ring, and go back to London's time. */
  function ringNext(which: 'quarter' | 'hour') {
    const t = londonTime();
    let start: number;
    let length: number;
    if (which === 'hour') {
      start = Math.ceil(t / HOUR) * HOUR;
      length = blowsAt(start / HOUR) * hour.every + 3;
    } else {
      const q = Math.ceil(t / (HOUR / 4));
      const n = mod(q - 1, 4) + 1;
      start = q * (HOUR / 4) - (n === 4 ? quarters.lead : 0);
      length = n * 5 * quarters.step + (n === 4 ? 0.5 : 3);
    }
    setSound(true);
    change({ kind: 'ring', which, label: which === 'hour' ? 'The next hour' : 'The next quarter', until: start + length, speed: 1 }, start - 2);
  }
  ringButtons.forEach(b => b.addEventListener('click', () => {
    if (show.kind === 'ring' && show.which === b.dataset.clockRing) now(); // a second press stops it
    else ringNext(b.dataset.clockRing as 'quarter' | 'hour');
  }));

  let written = -1;
  function tick(dt: number) {
    swing += dt;
    const settling = slide > 0;
    if (settling) {
      slide = Math.max(0, slide - dt);
      time = goal + (from - goal) * (1 - smooth(1 - slide / SETTLE));
    } else if (show.kind === 'now') {
      time = londonTime();
      swing = time;
    } else {
      time += dt * show.speed;
      if (show.speed === 1) swing = time;
      if (show.until && time > show.until) now();
    }
    const at = pose(time, swing, settling || show.speed > 4);

    // Bells that have sounded since the last picture
    const next = { strike: Math.floor(at.strike), quarter: Math.floor(at.quarter) };
    if (sound && !settling && show.speed <= 4) {
      if (next.strike === last.strike + 1) ring(164.8, 14, 1.5);
      if (next.quarter === last.quarter + 1) {
        const b = bellAt(next.quarter);
        if (b >= 0) ring(NOTES[b], 6 + b, 0.85);
      }
    }
    last = next;

    const s = Math.floor(time);
    if (digits && s !== written) {
      written = s;
      const two = (n: number) => String(Math.floor(n)).padStart(2, '0');
      const d = mod(s, DAY);
      digits.textContent = `${two(d / HOUR)}:${two((d / 60) % 60)}:${two(d % 60)}`;
    }
  }
  pose(time, swing, false);

  return {
    tick,
    now,
    /** For the timeline: start from a time of day such as "11:59:30", at a number of times the real speed. */
    story(at: string, speed = 1) {
      const [h, m, s] = at.split(':').map(Number);
      change({ kind: 'story', label: '', speed }, Math.floor(londonTime() / DAY) * DAY + h * HOUR + m * 60 + s);
    },
  };
}
