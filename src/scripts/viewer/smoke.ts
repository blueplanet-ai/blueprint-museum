import * as THREE from 'three';

/**
 * Soft smoke. Models draw each cloud as a solid lump named "Prop_Smoke_…", which the timeline moves and grows.
 * Here every lump becomes a cluster of soft pictures of smoke that always face the camera, tinted by the fire
 * near the ground and thinning out as the cloud spreads.
 */
export function softenSmoke(model: THREE.Object3D) {
  const lumps: THREE.Object3D[] = [];
  model.traverse(o => { if (/^Prop_Smoke_\d+$/.test(o.userData.name ?? o.name)) lumps.push(o); });
  if (!lumps.length) return null;

  const random = seeded(5);
  const pictures = [0, 1, 2, 3].map(() => smokePicture(random));
  const clouds = lumps.map(lump => {
    let warm = false;
    lump.traverse(o => {
      const m = (o as THREE.Mesh).material as THREE.Material | undefined;
      if (m?.name === 'Smoke_Warm') warm = true;
    });
    if ((lump as THREE.Mesh).isMesh) (lump as THREE.Mesh).geometry = new THREE.BufferGeometry();
    lump.clear();
    const materials = Array.from({ length: PIECES }, (_, i) => {
      const at = new THREE.Vector3(random() - 0.5, random() - 0.5, random() - 0.5).normalize().multiplyScalar(0.36 * Math.cbrt(random()));
      const glow = THREE.MathUtils.clamp((warm ? 0.6 : 0.2) - at.y * 1.4 + (random() - 0.5) * 0.3, 0, 1); // the fire lights it from below
      const material = new THREE.SpriteMaterial({
        map: pictures[i % pictures.length], transparent: true, depthWrite: false, rotation: random() * 0.9 - 0.45,
        color: SMOKE.clone().lerp(FIRELIT, glow),
      });
      const piece = new THREE.Sprite(material);
      piece.position.copy(at);
      piece.scale.setScalar(0.66 + 0.34 * random());
      piece.raycast = () => {};
      lump.add(piece);
      return material;
    });
    return { lump, materials };
  });
  return {
    /** Once a frame: thinner as each cloud grows. */
    update() {
      for (const { lump, materials } of clouds) {
        const opacity = 0.95 - 0.4 * Math.min(1, lump.scale.x / 80) ** 2;
        for (const m of materials) m.opacity = opacity;
      }
    },
  };
}

const PIECES = 9;
const SMOKE = new THREE.Color('#f6efe4');
const FIRELIT = new THREE.Color('#ffd096');

function seeded(seed: number) {
  return () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };
}

/** One puff: a ragged ball of noise, bright where it faces the sky and shaded underneath. */
function smokePicture(random: () => number) {
  const n = 256;
  const lattice = Array.from({ length: 64 * 64 }, random);
  const value = (x: number, y: number) => {
    const [i, j] = [Math.floor(x), Math.floor(y)];
    const ease = (t: number) => t * t * (3 - 2 * t);
    const [u, v] = [ease(x - i), ease(y - j)];
    const at = (a: number, b: number) => lattice[(b & 63) * 64 + (a & 63)];
    return THREE.MathUtils.lerp(THREE.MathUtils.lerp(at(i, j), at(i + 1, j), u), THREE.MathUtils.lerp(at(i, j + 1), at(i + 1, j + 1), u), v);
  };
  const billow = (x: number, y: number) => {
    let sum = 0;
    for (let o = 0, a = 0.5, f = 5; o < 5; o++, a *= 0.46, f *= 2.05) sum += a * Math.abs(2 * value(x * f + o * 9, y * f + o * 5) - 1);
    return sum; // round tops and thin creases
  };
  const height = new Float32Array(n * n);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const r = Math.hypot(x / n - 0.5, y / n - 0.5) * 2;
    height[y * n + x] = Math.max(0, 1 - r * r) ** 0.5 * 0.9 + (billow(x / n, y / n) - 0.36) * 1.0 - 0.1;
  }
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = n;
  const context = canvas.getContext('2d')!;
  const image = context.createImageData(n, n);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const h = height[y * n + x];
    const above = height[Math.max(0, y - 4) * n + x], left = height[y * n + Math.max(0, x - 4)];
    const light = THREE.MathUtils.clamp(0.84 + (h - above) * 1.1 + (h - left) * 0.5 - (y / n - 0.5) * 0.3, 0.55, 1);
    const edge = Math.hypot(x / n - 0.5, y / n - 0.5) * 2;
    const k = (y * n + x) * 4;
    image.data[k] = 255 * light;
    image.data[k + 1] = 255 * light * (0.965 + 0.035 * light);
    image.data[k + 2] = 255 * light * (0.92 + 0.08 * light);
    image.data[k + 3] = 255 * THREE.MathUtils.smoothstep(h, 0.05, 0.5) * (1 - THREE.MathUtils.smoothstep(edge, 0.75, 1));
  }
  context.putImageData(image, 0, 0);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}
