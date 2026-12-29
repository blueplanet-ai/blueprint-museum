import * as THREE from 'three';
import { BLUE_SKY, GOLDEN_SKY, setSky, skyMaterial, type Backdrop } from './sky';

/**
 * A photo-studio setting for small objects such as cars, with a choice of backdrops the visitor
 * can switch between. Models set `environment: showroom` in exhibit.md to use it.
 *
 * Every backdrop has its own reflections (an environment map made from a little scene of light
 * panels, walls or sky), a key light that casts soft shadows, a rim light that traces the outline
 * from behind, a soft contact shadow under the model, and a floor.
 */
const BACKDROPS: Backdrop[] = ['studio', 'sky', 'golden', 'garage', 'blueprint'];

interface Look {
  background: THREE.Color | THREE.Texture;
  fog?: THREE.Fog;
  exposure: number;
  envIntensity: number;
  key: { dir: THREE.Vector3; color: THREE.ColorRepresentation; intensity: number; shadow: number };
  rim: { dir: THREE.Vector3; color: THREE.ColorRepresentation; intensity: number };
  fill: { sky: THREE.ColorRepresentation; ground: THREE.ColorRepresentation; intensity: number };
}

const v = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z).normalize();

/** Glossy paint, matte rubber and carbon, bright metal. Matched by Blender material name. */
const FINISHES: [RegExp, Partial<THREE.MeshPhysicalMaterial>][] = [
  [/^(Paint_|Livery)/, { roughness: 0.32, clearcoat: 1, clearcoatRoughness: 0.03 }],
  [/^Carbon$/, { roughness: 0.42, clearcoat: 0.35, clearcoatRoughness: 0.25 }],
  [/^(Tyre_Rubber|Fuel_Cell_Rubber)/, { roughness: 0.93 }],
  [/^(Black_Satin|Engine_Black)/, { roughness: 0.62 }],
  [/^(Steel_Bright|Aluminium)/, { metalness: 1, roughness: 0.22 }],
  [/^Steel_Exhaust/, { metalness: 1, roughness: 0.3 }],
  [/^Windscreen/, { roughness: 0.02 }],
];

function canvasTexture(size: number, draw: (g: CanvasRenderingContext2D, s: number) => void, srgb = true) {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  draw(c.getContext('2d')!, size);
  const t = new THREE.CanvasTexture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

/** White in the middle, fading to nothing at the edge: for floors that melt into the background. */
const radialFade = (inner = 0.35) =>
  canvasTexture(256, (g, s) => {
    const r = g.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s / 2);
    r.addColorStop(0, '#fff');
    r.addColorStop(inner, '#fff');
    r.addColorStop(1, '#000');
    g.fillStyle = r;
    g.fillRect(0, 0, s, s);
  }, false);

/** A soft dark pool under the model, so it sits on the floor rather than floating over it. */
function contactShadow(width: number, length: number) {
  const tex = canvasTexture(256, (g, s) => {
    g.translate(s / 2, s / 2);
    const r = g.createRadialGradient(0, 0, 0, 0, 0, s / 2);
    r.addColorStop(0, 'rgba(0,0,0,0.85)');
    r.addColorStop(0.5, 'rgba(0,0,0,0.45)');
    r.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = r;
    g.fillRect(-s / 2, -s / 2, s, s);
  }, false);
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(width, length),
    new THREE.MeshBasicMaterial({ color: 0x000000, alphaMap: tex, transparent: true, depthWrite: false, opacity: 0.75 }),
  );
  m.rotation.x = -Math.PI / 2;
  m.renderOrder = 1;
  return m;
}

/** Emissive rectangle, for light panels seen in reflections. */
function panel(w: number, h: number, color: THREE.ColorRepresentation, intensity: number) {
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(w, h),
    new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(intensity), side: THREE.DoubleSide, fog: false }),
  );
  return m;
}

/** A room for reflections: a box of the given colour with light panels in it. */
function reflectionRoom(wall: THREE.ColorRepresentation, floor: THREE.ColorRepresentation, size: [number, number, number]) {
  const s = new THREE.Scene();
  const [w, h, d] = size;
  const box = new THREE.Mesh(
    new THREE.BoxGeometry(w, h, d),
    [wall, wall, wall, floor, wall, wall].map(c => new THREE.MeshBasicMaterial({ color: c, side: THREE.BackSide })),
  );
  box.position.y = h / 2 - 0.5;
  s.add(box);
  return s;
}

export function addShowroomEnvironment(scene: THREE.Scene, renderer: THREE.WebGLRenderer) {
  renderer.toneMapping = THREE.NeutralToneMapping; // keeps the livery's reds red, unlike AgX
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;

  const pmrem = new THREE.PMREMGenerator(renderer);
  const envMaps = new Map<Backdrop, THREE.Texture>();

  // --- Lights shared by every backdrop ---
  const key = new THREE.DirectionalLight(0xffffff, 3);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.bias = -0.0003;
  key.shadow.normalBias = 0.02;
  key.shadow.radius = 4;
  const rim = new THREE.DirectionalLight(0xffffff, 2);
  const fill = new THREE.HemisphereLight(0xffffff, 0x000000, 0.3);
  // With the floor hidden the car can be seen from below, where no light reaches: one more, from under it.
  const under = new THREE.DirectionalLight(0xffffff, 3);
  under.visible = false;
  scene.add(key, key.target, rim, rim.target, fill, under, under.target);

  // Floors and scenery for each backdrop, built once the model's size is known.
  const sets = new Map<Backdrop, THREE.Group>();
  const shadowCatcher = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.ShadowMaterial({ opacity: 0.45 }));
  shadowCatcher.rotation.x = -Math.PI / 2;
  shadowCatcher.receiveShadow = true;
  let contact: THREE.Mesh | null = null;
  const grounds: THREE.Object3D[] = []; // what the ground button hides: the floors, and the whole track
  let groundShown = true;
  let shadowsOn = true;
  function showGround() {
    for (const g of grounds) g.visible = groundShown;
    shadowCatcher.visible = groundShown;
    under.visible = !groundShown;
    if (contact) contact.visible = groundShown && shadowsOn;
  }
  const floorY = { value: 0 };

  const skyMat = skyMaterial(GOLDEN_SKY);
  const sky = new THREE.Mesh(new THREE.SphereGeometry(900, 32, 32), skyMat);
  const outdoor = (name: Backdrop) => name === 'golden' || name === 'sky';

  const looks: Partial<Record<Backdrop, Look>> = {
    studio: {
      background: new THREE.Color('#0c0e13'),
      exposure: 1.0,
      envIntensity: 1.0,
      key: { dir: v(0.35, 1, 0.45), color: 0xfff4e8, intensity: 2.6, shadow: 0.55 },
      rim: { dir: v(-0.6, 0.5, -0.8), color: 0xdfe8ff, intensity: 2.4 },
      fill: { sky: 0xdfe8ff, ground: 0x111111, intensity: 0.25 },
    },
    garage: {
      background: new THREE.Color('#2a2d33'),
      exposure: 1.0,
      envIntensity: 0.9,
      key: { dir: v(0.1, 1, 0.15), color: 0xf2f6ff, intensity: 2.2, shadow: 0.5 },
      rim: { dir: v(-0.7, 0.45, -0.6), color: 0xffffff, intensity: 1.4 },
      fill: { sky: 0xeef2ff, ground: 0x3a3c40, intensity: 0.45 },
    },
    golden: {
      background: new THREE.Color('#e7a26c'),
      fog: new THREE.Fog(new THREE.Color(0.93, 0.68, 0.5), 60, 420),
      exposure: 1.0,
      envIntensity: 1.0,
      key: { dir: GOLDEN_SKY.sun.clone(), color: 0xffc58a, intensity: 3.6, shadow: 0.6 },
      rim: { dir: v(0.6, 0.35, -0.7), color: 0x9fc0ff, intensity: 0.9 },
      fill: { sky: 0x9fbce8, ground: 0x6a5a48, intensity: 0.8 },
    },
    sky: {
      background: new THREE.Color('#9cc0ec'),
      fog: new THREE.Fog(new THREE.Color(0.8, 0.86, 0.93), 80, 480),
      exposure: 1.0,
      envIntensity: 1.0,
      key: { dir: BLUE_SKY.sun.clone(), color: 0xfff8ee, intensity: 3.2, shadow: 0.55 },
      rim: { dir: v(0.6, 0.4, -0.7), color: 0xdce9ff, intensity: 0.8 },
      fill: { sky: 0xb8d4ff, ground: 0x5d5a50, intensity: 0.9 },
    },
    blueprint: {
      background: new THREE.Color('#1d4e89'),
      exposure: 1.0,
      envIntensity: 1.0,
      key: { dir: v(0.4, 1, 0.5), color: 0xffffff, intensity: 2.4, shadow: 0.4 },
      rim: { dir: v(-0.5, 0.6, -0.8), color: 0xcfe2ff, intensity: 1.8 },
      fill: { sky: 0xe6efff, ground: 0x1d4e89, intensity: 0.45 },
    },
  };

  function envMap(name: Backdrop) {
    let tex = envMaps.get(name);
    if (tex) return tex;
    let s: THREE.Scene;
    if (name === 'studio') {
      // Dark hall with a big soft box overhead and two tall strips to the sides: long clean
      // highlights along the bodywork, as in a car photo studio.
      s = reflectionRoom('#07080b', '#0b0c0f', [30, 12, 30]);
      const top = panel(8, 3.5, 0xffffff, 6);
      top.rotation.x = Math.PI / 2;
      top.position.set(0, 6, 0);
      const left = panel(1.6, 6, 0xfff2e2, 5);
      left.position.set(-8, 3, 2);
      left.rotation.y = Math.PI / 2;
      const right = panel(1.6, 6, 0xe6eeff, 4);
      right.position.set(8, 3, -2);
      right.rotation.y = -Math.PI / 2;
      const back = panel(12, 1.5, 0xffffff, 2.5);
      back.position.set(0, 2.5, -12);
      s.add(top, left, right, back);
    } else if (name === 'garage') {
      s = reflectionRoom('#55595f', '#6b6e72', [14, 5.5, 22]);
      for (let i = -3; i <= 3; i++) {
        const strip = panel(0.25, 3.2, 0xf4f8ff, 6);
        strip.rotation.x = Math.PI / 2;
        strip.position.set(i * 1.8, 4.9, 0);
        s.add(strip);
      }
      const door = panel(10, 4, 0xfff0dc, 1.6); // the open garage door, daylight outside
      door.position.set(0, 1.6, 10.9);
      s.add(door);
    } else if (outdoor(name)) {
      s = new THREE.Scene();
      s.add(new THREE.Mesh(new THREE.SphereGeometry(100, 32, 32), skyMaterial(name === 'sky' ? BLUE_SKY : GOLDEN_SKY)));
      const ground = new THREE.Mesh(new THREE.CircleGeometry(90, 32), new THREE.MeshBasicMaterial({ color: '#4b4540' }));
      ground.rotation.x = -Math.PI / 2;
      ground.position.y = -0.5;
      s.add(ground);
    } else {
      s = reflectionRoom('#4a5f7a', '#2a3a50', [30, 12, 30]);
      const top = panel(8, 4, 0xffffff, 2.6);
      top.rotation.x = Math.PI / 2;
      top.position.set(0, 6, 0);
      const side = panel(1.4, 5, 0xffffff, 1.6);
      side.position.set(-8, 3, 0);
      side.rotation.y = Math.PI / 2;
      s.add(top, side);
    }
    tex = pmrem.fromScene(s, 0.02, 0.1, 400).texture;
    envMaps.set(name, tex);
    return tex;
  }

  function buildSets(box: THREE.Box3) {
    const size = box.getSize(new THREE.Vector3());
    const center = box.getCenter(new THREE.Vector3());
    const y = box.min.y;
    floorY.value = y;
    const long = Math.max(size.x, size.z);
    const alongX = size.x > size.z;

    shadowCatcher.position.set(center.x, y + 0.001, center.z);
    contact = contactShadow(alongX ? size.x * 1.15 : size.x * 1.35, alongX ? size.z * 1.35 : size.z * 1.15);
    contact.position.set(center.x, y + 0.003, center.z);
    scene.add(shadowCatcher, contact);

    // Shadow box sized to the model.
    const half = long * 0.9;
    Object.assign(key.shadow.camera, { left: -half, right: half, top: half, bottom: -half, near: 0.1, far: long * 6 });
    key.shadow.camera.updateProjectionMatrix();
    key.target.position.copy(center);
    rim.target.position.copy(center);
    under.target.position.copy(center);
    under.position.copy(center).add(new THREE.Vector3(3, -10, 2));

    // Showroom: a polished dark plinth floor that fades into the dark, with a pool of light.
    const showroom = new THREE.Group();
    {
      const floor = new THREE.Mesh(
        new THREE.CircleGeometry(long * 2.2, 64),
        new THREE.MeshStandardMaterial({
          color: '#262931',
          roughness: 0.55,
          metalness: 0,
          map: canvasTexture(256, (g, s) => {
            const r = g.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s / 2);
            r.addColorStop(0, '#ffffff');
            r.addColorStop(0.3, '#b4b4b8');
            r.addColorStop(1, '#202024');
            g.fillStyle = r;
            g.fillRect(0, 0, s, s);
          }),
          alphaMap: radialFade(0.45),
          transparent: true,
        }),
      );
      floor.rotation.x = -Math.PI / 2;
      floor.position.set(center.x, y, center.z);
      floor.receiveShadow = true;
      showroom.add(floor);
      grounds.push(floor);
    }

    // Pit lane garage: epoxy floor with painted bay lines, walls, strip lights, tyre stacks and
    // tool cabinets along the wall.
    const pitlane = new THREE.Group();
    {
      const W = 9, D = 14, H = 4.6; // half width, half depth, height
      const floorTex = canvasTexture(1024, (g, s) => {
        g.fillStyle = '#7d8187';
        g.fillRect(0, 0, s, s);
        // Epoxy speckle.
        for (let i = 0; i < 9000; i++) {
          g.fillStyle = `rgba(${Math.random() < 0.5 ? '255,255,255' : '0,0,0'},${Math.random() * 0.06})`;
          g.fillRect(Math.random() * s, Math.random() * s, 2, 2);
        }
        // Bay outline and centre line.
        g.strokeStyle = '#e8c547';
        g.lineWidth = 10;
        g.strokeRect(s * 0.3, s * 0.18, s * 0.4, s * 0.64);
        g.strokeStyle = 'rgba(255,255,255,0.8)';
        g.lineWidth = 6;
        g.setLineDash([30, 24]);
        g.beginPath();
        g.moveTo(s * 0.5, s * 0.05);
        g.lineTo(s * 0.5, s * 0.15);
        g.moveTo(s * 0.5, s * 0.85);
        g.lineTo(s * 0.5, s * 0.95);
        g.stroke();
      });
      const floor = new THREE.Mesh(
        new THREE.PlaneGeometry(W * 2, D * 2),
        new THREE.MeshStandardMaterial({ map: floorTex, roughness: 0.38, metalness: 0 }),
      );
      floor.rotation.x = -Math.PI / 2;
      if (alongX) floor.rotation.z = Math.PI / 2;
      floor.position.set(center.x, y, center.z);
      floor.receiveShadow = true;
      pitlane.add(floor);
      grounds.push(floor);

      const wallTex = canvasTexture(512, (g, s) => {
        g.fillStyle = '#d9dbde';
        g.fillRect(0, 0, s, s);
        g.fillStyle = '#3a3d44';
        g.fillRect(0, s * 0.72, s, s * 0.28); // dark lower band
        g.fillStyle = '#c8462e';
        g.fillRect(0, s * 0.70, s, s * 0.02); // thin red stripe
        g.strokeStyle = 'rgba(0,0,0,0.12)';
        g.lineWidth = 2;
        for (let x = 0; x < s; x += s / 4) {
          g.beginPath();
          g.moveTo(x, 0);
          g.lineTo(x, s * 0.7);
          g.stroke();
        }
      });
      wallTex.wrapS = THREE.RepeatWrapping;
      const wallMat = (repeat: number) => {
        const t = wallTex.clone();
        t.repeat.set(repeat, 1);
        t.needsUpdate = true;
        return new THREE.MeshStandardMaterial({ map: t, roughness: 0.8 });
      };
      const room = new THREE.Group();
      const back = new THREE.Mesh(new THREE.PlaneGeometry(W * 2, H), wallMat(4));
      back.position.set(0, H / 2, -D);
      const left = new THREE.Mesh(new THREE.PlaneGeometry(D * 2, H), wallMat(6));
      left.rotation.y = Math.PI / 2;
      left.position.set(-W, H / 2, 0);
      const right = left.clone();
      right.rotation.y = -Math.PI / 2;
      right.position.set(W, H / 2, 0);
      const ceiling = new THREE.Mesh(new THREE.PlaneGeometry(W * 2, D * 2), new THREE.MeshStandardMaterial({ color: '#4a4d52', roughness: 0.9 }));
      ceiling.rotation.x = Math.PI / 2;
      ceiling.position.y = H;
      room.add(back, left, right, ceiling);
      // Open garage door: a bright opening to the pit lane.
      const door = new THREE.Mesh(new THREE.PlaneGeometry(W * 2, H), new THREE.MeshBasicMaterial({ color: new THREE.Color('#fff3e0').multiplyScalar(1.3), fog: false }));
      door.position.set(0, H / 2, D);
      door.rotation.y = Math.PI;
      room.add(door);
      for (let i = -2; i <= 2; i++) {
        const strip = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.05, 4), new THREE.MeshBasicMaterial({ color: new THREE.Color('#f4f8ff').multiplyScalar(2) }));
        strip.position.set(i * 2.6, H - 0.05, -2);
        const strip2 = strip.clone();
        strip2.position.z = 4;
        room.add(strip, strip2);
      }
      // Tyre stacks (slicks, as in 1988) and red tool cabinets along the side walls.
      const tyreMat = new THREE.MeshStandardMaterial({ color: '#151515', roughness: 0.9 });
      const tyreGeo = new THREE.CylinderGeometry(0.33, 0.33, 0.38, 32);
      for (const [x, z, n] of [[-W + 0.6, -D + 1.2, 4], [-W + 0.6, -D + 2.0, 3], [W - 0.6, -D + 1.2, 4], [W - 0.6, -D + 2.0, 2]] as const) {
        for (let k = 0; k < n; k++) {
          const t = new THREE.Mesh(tyreGeo, tyreMat);
          t.position.set(x, 0.19 + k * 0.39, z);
          t.castShadow = t.receiveShadow = true;
          room.add(t);
        }
      }
      const cabMat = new THREE.MeshStandardMaterial({ color: '#b7271c', roughness: 0.35, metalness: 0.2 });
      const topMat = new THREE.MeshStandardMaterial({ color: '#8a8d92', roughness: 0.3, metalness: 1 });
      for (const z of [-4, -1.6, 0.8]) {
        const cab = new THREE.Mesh(new THREE.BoxGeometry(0.6, 1.0, 1.9), cabMat);
        cab.position.set(-W + 0.35, 0.5, z);
        const top = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.04, 1.92), topMat);
        top.position.set(-W + 0.35, 1.02, z);
        cab.castShadow = cab.receiveShadow = true;
        room.add(cab, top);
      }
      if (alongX) room.rotation.y = Math.PI / 2;
      room.position.set(center.x, y, center.z);
      pitlane.add(room);
    }

    // Track at golden hour: asphalt with a kerb and grass, under a low sun.
    const track = new THREE.Group();
    {
      const asphalt = canvasTexture(512, (g, s) => {
        g.fillStyle = '#5c5c5e';
        g.fillRect(0, 0, s, s);
        for (let i = 0; i < 30000; i++) {
          const c = 55 + Math.random() * 80;
          g.fillStyle = `rgba(${c},${c},${c + 2},0.5)`;
          g.fillRect(Math.random() * s, Math.random() * s, 1.5, 1.5);
        }
      });
      asphalt.wrapS = asphalt.wrapT = THREE.RepeatWrapping;
      asphalt.repeat.set(30, 30);
      const roadW = 13;
      const road = new THREE.Mesh(new THREE.PlaneGeometry(roadW, 600), new THREE.MeshStandardMaterial({ map: asphalt, roughness: 0.85 }));
      road.rotation.x = -Math.PI / 2;
      road.receiveShadow = true;
      const kerbTex = canvasTexture(256, (g, s) => {
        g.fillStyle = '#f2f2f0';
        g.fillRect(0, 0, s, s);
        g.fillStyle = '#c8241c';
        g.fillRect(0, 0, s, s / 2);
      });
      kerbTex.wrapS = kerbTex.wrapT = THREE.RepeatWrapping;
      kerbTex.repeat.set(1, 600);
      const kerbMat = new THREE.MeshStandardMaterial({ map: kerbTex, roughness: 0.6 });
      const grassTex = canvasTexture(256, (g, s) => {
        g.fillStyle = '#5d6e2f';
        g.fillRect(0, 0, s, s);
        for (let i = 0; i < 8000; i++) {
          g.fillStyle = `rgba(${60 + Math.random() * 60},${80 + Math.random() * 60},${20 + Math.random() * 30},0.5)`;
          g.fillRect(Math.random() * s, Math.random() * s, 1, 3);
        }
      });
      grassTex.wrapS = grassTex.wrapT = THREE.RepeatWrapping;
      grassTex.repeat.set(120, 120);
      const grass = new THREE.Mesh(new THREE.PlaneGeometry(1200, 1200), new THREE.MeshStandardMaterial({ map: grassTex, roughness: 1 }));
      grass.rotation.x = -Math.PI / 2;
      grass.position.y = -0.06; // well below the road, so the two never flicker
      grass.receiveShadow = true;
      const strip = new THREE.Group();
      strip.add(road);
      for (const side of [-1, 1]) {
        const kerb = new THREE.Mesh(new THREE.PlaneGeometry(1.0, 600), kerbMat);
        kerb.rotation.x = -Math.PI / 2;
        kerb.position.set(side * (roadW / 2 + 0.5), 0.01, 0);
        kerb.receiveShadow = true;
        const line = new THREE.Mesh(new THREE.PlaneGeometry(0.18, 600), new THREE.MeshStandardMaterial({ color: '#efefea', roughness: 0.6 }));
        line.rotation.x = -Math.PI / 2;
        line.position.set(side * (roadW / 2 - 0.4), 0.01, 0);
        strip.add(kerb, line);
      }
      // A low pit wall and catch fence along one side, fading into the haze.
      const wall = new THREE.Mesh(new THREE.BoxGeometry(0.4, 1.1, 600), new THREE.MeshStandardMaterial({ color: '#d8d8d4', roughness: 0.8 }));
      wall.position.set(-(roadW / 2 + 4), 0.55, 0);
      wall.castShadow = wall.receiveShadow = true;
      strip.add(wall);
      for (let z = -300; z <= 300; z += 6) {
        const post = new THREE.Mesh(new THREE.BoxGeometry(0.08, 3.2, 0.08), new THREE.MeshStandardMaterial({ color: '#6b6e72', metalness: 0.8, roughness: 0.4 }));
        post.position.set(-(roadW / 2 + 4), 2.1, z);
        strip.add(post);
      }
      // The car sits a little off the racing line, in the right half of the road.
      if (alongX) {
        strip.rotation.y = Math.PI / 2;
        strip.position.z = 2;
      } else {
        strip.position.x = -2;
      }
      track.add(strip, grass);
      grounds.push(strip, grass);
      track.position.set(center.x, y, center.z);
    }

    // Blueprint: a drawing-board grid on blueprint blue.
    const blueprint = new THREE.Group();
    {
      const grid = canvasTexture(1024, (g, s) => {
        g.fillStyle = '#1d4e89';
        g.fillRect(0, 0, s, s);
        const step = s / 40;
        for (let i = 0; i <= 40; i++) {
          g.strokeStyle = i % 5 === 0 ? 'rgba(255,255,255,0.42)' : 'rgba(255,255,255,0.14)';
          g.lineWidth = i % 5 === 0 ? 2.2 : 1;
          g.beginPath();
          g.moveTo(i * step, 0);
          g.lineTo(i * step, s);
          g.moveTo(0, i * step);
          g.lineTo(s, i * step);
          g.stroke();
        }
      });
      const span = Math.ceil(long * 4); // one minor square = span / 40 m
      const floor = new THREE.Mesh(
        new THREE.PlaneGeometry(span, span),
        new THREE.MeshStandardMaterial({ map: grid, roughness: 0.9, alphaMap: radialFade(0.3), transparent: true }),
      );
      floor.rotation.x = -Math.PI / 2;
      floor.position.set(center.x, y, center.z);
      floor.receiveShadow = true;
      blueprint.add(floor);
      grounds.push(floor);
    }

    sets.set('studio', showroom);
    sets.set('garage', pitlane);
    sets.set('golden', track);
    sets.set('sky', track); // the same track, at midday
    sets.set('blueprint', blueprint);
    for (const g of sets.values()) {
      g.visible = false;
      scene.add(g);
    }
  }

  let current: Backdrop = 'studio';
  function apply(name: Backdrop) {
    current = name;
    const look = looks[name];
    if (!look) return; // the showroom has no black sky
    for (const g of sets.values()) g.visible = false;
    sets.get(name)!.visible = true;
    sky.visible = outdoor(name);
    if (outdoor(name)) setSky(skyMat, name === 'sky' ? BLUE_SKY : GOLDEN_SKY);
    scene.background = outdoor(name) ? null : look.background;
    scene.fog = look.fog ?? null;
    scene.environment = envMap(name);
    scene.environmentIntensity = look.envIntensity;
    renderer.toneMappingExposure = look.exposure;
    const c = key.target.position;
    key.color.set(look.key.color);
    key.intensity = look.key.intensity;
    key.position.copy(c).addScaledVector(look.key.dir, key.shadow.camera.far / 2);
    (shadowCatcher.material as THREE.ShadowMaterial).opacity = look.key.shadow;
    rim.color.set(look.rim.color);
    rim.intensity = look.rim.intensity;
    rim.position.copy(c).addScaledVector(look.rim.dir, 10);
    fill.color.set(look.fill.sky);
    fill.groundColor.set(look.fill.ground);
    fill.intensity = look.fill.intensity;
  }
  scene.add(sky);

  return {
    update(camera: THREE.Camera) {
      sky.position.copy(camera.position);
    },
    prepareModel(model: THREE.Object3D) {
      model.traverse(o => {
        const mesh = o as THREE.Mesh;
        if (!mesh.isMesh) return;
        mesh.castShadow = mesh.receiveShadow = true;
        for (const m of [mesh.material].flat() as THREE.MeshPhysicalMaterial[]) {
          const finish = FINISHES.find(([re]) => re.test(m.name))?.[1];
          if (finish) Object.assign(m, finish);
          if (m.map) m.map.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
          m.needsUpdate = true;
        }
      });
      buildSets(new THREE.Box3().setFromObject(model));
      apply(current);
    },
    setShadows(on: boolean) {
      key.castShadow = on;
      shadowsOn = on;
      showGround();
    },
    setGround(show: boolean) {
      groundShown = show;
      showGround();
    },
    groundLevel: () => floorY.value,
    backdrops: BACKDROPS,
    setBackdrop: apply,
    get backdrop() {
      return current;
    },
  };
}
