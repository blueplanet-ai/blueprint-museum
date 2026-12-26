import * as THREE from 'three';

/**
 * The museum's shared backdrops. Every exhibit offers Studio, Blue sky and Golden hour in Explore;
 * some add their own (the MP4/4's garage and blueprint grid). A visitor's pick is remembered and
 * carried to every exhibit that offers it.
 */
export const BACKDROP_LABELS = {
  studio: 'Studio',
  sky: 'Blue sky',
  golden: 'Golden hour',
  garage: 'Garage',
  blueprint: 'Blueprint',
  space: 'Space', // black sky and a hard sun, for exhibits that leave the Earth
} as const;
export type Backdrop = keyof typeof BACKDROP_LABELS;
export const SHARED_BACKDROPS: Backdrop[] = ['studio', 'sky', 'golden'];

const v = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z).normalize();
const c = (r: number, g: number, b: number) => new THREE.Vector3(r, g, b);

/** A sky: colours from the horizon up, below the horizon, and the sun with its glow. */
export interface SkyPreset {
  sun: THREE.Vector3; // direction to the sun
  horizon: THREE.Vector3;
  low: THREE.Vector3;
  mid: THREE.Vector3;
  zenith: THREE.Vector3;
  ground: THREE.Vector3;
  glow: THREE.Vector3; // haze around the sun
  disc: THREE.Vector3; // the sun itself (bright, so it blooms past white)
}

/** Low warm sun, peach horizon, blue overhead. */
export const GOLDEN_SKY: SkyPreset = {
  sun: v(-0.55, 0.36, 0.8),
  horizon: c(0.98, 0.62, 0.36),
  low: c(0.85, 0.66, 0.52),
  mid: c(0.38, 0.55, 0.78),
  zenith: c(0.16, 0.3, 0.56),
  ground: c(0.42, 0.36, 0.28),
  glow: c(1.0, 0.6, 0.3),
  disc: c(20, 14, 8),
};

/** Clear midday: high white sun, pale horizon, deep blue overhead. */
export const BLUE_SKY: SkyPreset = {
  sun: v(-0.42, 0.78, 0.62),
  horizon: c(0.84, 0.89, 0.95),
  low: c(0.66, 0.79, 0.93),
  mid: c(0.4, 0.6, 0.88),
  zenith: c(0.16, 0.36, 0.72),
  ground: c(0.5, 0.5, 0.47),
  glow: c(0.35, 0.33, 0.28),
  disc: c(18, 17, 15),
};

/** High up on the way out of the air: deeper blue, and haze instead of land below. */
export const THIN_AIR: SkyPreset = {
  ...BLUE_SKY,
  horizon: c(0.42, 0.64, 0.95),
  low: c(0.26, 0.48, 0.88),
  mid: c(0.11, 0.29, 0.7),
  zenith: c(0.03, 0.12, 0.42),
  ground: c(0.3, 0.5, 0.82),
};

/**
 * A sky dome material (put it on a large inward-facing sphere centred on the camera).
 * `stretch` carries the horizon's colours that many times higher, for a tall model seen against the upper sky.
 */
export function skyMaterial(preset: SkyPreset, stretch = 1) {
  const m = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    uniforms: {
      ...Object.fromEntries(Object.entries(preset).map(([k, val]) => [k, { value: val.clone() }])),
      stretch: { value: stretch },
      light: { value: 1 }, // 0: black, for leaving the air
    },
    vertexShader: /* glsl */ `
      varying vec3 vDirection;
      void main() {
        vDirection = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 sun, horizon, low, mid, zenith, ground, glow, disc;
      uniform float stretch, light;
      varying vec3 vDirection;
      void main() {
        vec3 d = normalize(vDirection);
        float h = d.y > 0.0 ? d.y / stretch : d.y;
        vec3 c = mix(horizon, low, clamp(h / 0.10, 0.0, 1.0));
        c = mix(c, mid, clamp((h - 0.08) / 0.30, 0.0, 1.0));
        c = mix(c, zenith, clamp((h - 0.35) / 0.55, 0.0, 1.0));
        if (h < 0.0) c = mix(ground, horizon, clamp(1.0 + h * 12.0, 0.0, 1.0));
        float s = max(dot(d, sun), 0.0);
        c += glow * (pow(s, 8.0) * 0.45 + pow(s, 90.0) * 0.9) + disc * smoothstep(0.9993, 0.9996, s);
        gl_FragColor = vec4(c * light, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
  return m;
}

/** Switch a sky material made by skyMaterial to another preset. */
export function setSky(material: THREE.ShaderMaterial, preset: SkyPreset, stretch = 1) {
  for (const [k, val] of Object.entries(preset)) (material.uniforms[k].value as THREE.Vector3).copy(val);
  material.uniforms.stretch.value = stretch;
}

/** Read the visitor's saved backdrop (older pages saved the MP4/4's own names). */
export function savedBackdrop(): Backdrop | null {
  const OLD: Record<string, Backdrop> = { showroom: 'studio', pitlane: 'garage', track: 'golden' };
  try {
    const saved = localStorage.getItem('backdrop');
    if (!saved) return null;
    const name = OLD[saved] ?? saved;
    return name in BACKDROP_LABELS ? (name as Backdrop) : null;
  } catch {
    return null;
  }
}

export function saveBackdrop(name: Backdrop) {
  try { localStorage.setItem('backdrop', name); } catch {}
}
