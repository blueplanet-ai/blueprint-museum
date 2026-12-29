import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { BLUE_SKY, skyMaterial, type Backdrop } from './sky';

// Sun direction in viewer space (Blender Z-up turned Y-up), matching Sun_GoldenHour in the .blend.
const SUN = new THREE.Vector3(-0.522, 0.339, 0.783).normalize();
// Haze colour near the horizon, so far hills and water fade into the sky behind them.
const HAZE = new THREE.Color(0.95, 0.56, 0.33);

// Midday, for the Blue sky backdrop: the sun higher in the same quarter of the sky.
const DAY_SUN = new THREE.Vector3(-0.42, 0.78, 0.62).normalize();

/**
 * Golden-hour sky with a sun glow, sun shadows, a thin haze, and moving water, matching the
 * Golden Gate .blend world. Models set `environment: bay` in exhibit.md to use it.
 * Golden hour is its own look; Blue sky and Studio are the museum's shared alternatives.
 */
export function addBayEnvironment(scene: THREE.Scene, renderer: THREE.WebGLRenderer) {
  const sky = new THREE.Mesh(
    new THREE.SphereGeometry(1300, 32, 64),
    new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      uniforms: { sun: { value: SUN } },
      vertexShader: /* glsl */ `
        varying vec3 vDirection;
        void main() {
          vDirection = position;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        }`,
      fragmentShader: /* glsl */ `
        uniform vec3 sun;
        varying vec3 vDirection;
        void main() {
          vec3 d = normalize(vDirection);
          float h = d.y;
          vec3 c = mix(vec3(1.0, 0.262, 0.044), vec3(0.93, 0.451, 0.175), clamp(h / 0.12, 0.0, 1.0));
          c = mix(c, vec3(0.188, 0.305, 0.462), clamp((h - 0.12) / 0.20, 0.0, 1.0));
          c = mix(c, vec3(0.011, 0.033, 0.089), clamp((h - 0.32) / 0.43, 0.0, 1.0));
          // Sun disc and the glow of the haze around it.
          float s = max(dot(d, sun), 0.0);
          c += vec3(1.0, 0.62, 0.32) * (pow(s, 12.0) * 0.35 + pow(s, 120.0) * 0.8) + vec3(30.0, 22.0, 14.0) * smoothstep(0.9994, 0.9997, s);
          gl_FragColor = vec4(c * 1.45, 1.0);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    }),
  );
  const goldenSkyMat = sky.material;
  const blueSkyMat = skyMaterial(BLUE_SKY);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envOf = (m: THREE.Material) => {
    const s = new THREE.Scene();
    s.add(new THREE.Mesh(sky.geometry, m));
    return pmrem.fromScene(s, 0, 1, 2000).texture;
  };
  const goldenEnv = envOf(goldenSkyMat);
  let blueEnv: THREE.Texture | null = null;
  let roomEnv: THREE.Texture | null = null;
  scene.add(sky);
  const goldenFog = new THREE.FogExp2(HAZE, 0.0011);
  const blueFog = new THREE.FogExp2(new THREE.Color(0.72, 0.8, 0.9), 0.0007);

  // Sun shadows over the bridge and its approaches (the model is about 300 units long).
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  const sun = new THREE.DirectionalLight(new THREE.Color(1.0, 0.78, 0.52), 5.5);
  sun.position.copy(SUN).multiplyScalar(400);
  sun.castShadow = true;
  sun.shadow.mapSize.set(4096, 4096);
  // Seen from the sun, the bridge is a long low strip, so the shadow box is wide and short.
  Object.assign(sun.shadow.camera, { left: -150, right: 150, top: 60, bottom: -50, near: 150, far: 700 });
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.04;
  scene.add(sun.target);
  const goldenShadowBox = { left: -150, right: 150, top: 60, bottom: -50, near: 150, far: 700 };

  // A hemisphere light has no specular, so the blue fill doesn't glint off the water.
  const fill = new THREE.HemisphereLight(new THREE.Color(0.65, 0.8, 1.0), 0x000000, 0.45);

  const waterNormals = makeWaterNormals();
  const water = new THREE.Mesh(
    new THREE.PlaneGeometry(2200, 2200),
    new THREE.MeshStandardMaterial({
      color: new THREE.Color(0.004, 0.02, 0.032),
      roughness: 0.1,
      metalness: 0,
      normalMap: waterNormals,
      normalScale: new THREE.Vector2(0.16, 0.16),
    }),
  );
  water.rotation.x = -Math.PI / 2;
  water.receiveShadow = true;
  // Blend two copies of the wave texture drifting in different directions, so it never looks like
  // one picture sliding by.
  const waveTime = { value: 0 };
  water.material.onBeforeCompile = shader => {
    shader.uniforms.waveTime = waveTime;
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <normalmap_pars_fragment>', '#include <normalmap_pars_fragment>\nuniform float waveTime;')
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        vec2 waveUv = vNormalMapUv * 200.0;
        vec3 w1 = texture2D(normalMap, waveUv + vec2(waveTime * 0.004, waveTime * 0.0015)).xyz * 2.0 - 1.0;
        vec3 w2 = texture2D(normalMap, waveUv * 2.7 + vec2(-waveTime * 0.002, waveTime * 0.005)).xyz * 2.0 - 1.0;
        // Calm the ripples with distance, where they would only shimmer.
        float waveFade = mix(1.0, 0.3, smoothstep(40.0, 500.0, length(vViewPosition)));
        vec3 mapN = normalize(vec3((w1.xy + w2.xy * 0.6) * normalScale * waveFade, 1.0));
        normal = normalize(tbn * mapN);`,
      );
  };
  scene.add(sun, fill, water);

  // Backdrops. Golden hour is the bay's own look.
  let current: Backdrop = 'golden';
  function setBackdrop(name: Backdrop) {
    current = name;
    const golden = name === 'golden';
    const day = name === 'sky';
    sky.visible = golden || day;
    sky.material = day ? blueSkyMat : goldenSkyMat;
    if (golden) scene.environment = goldenEnv;
    else if (day) scene.environment = blueEnv ??= envOf(blueSkyMat);
    else scene.environment = roomEnv ??= pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.background = sky.visible ? null : new THREE.Color('#12151c');
    scene.fog = golden ? goldenFog : day ? blueFog : null;
    sun.position.copy(golden ? SUN : day ? DAY_SUN : new THREE.Vector3(3, 5, 4).normalize()).multiplyScalar(400);
    sun.color.set(golden ? new THREE.Color(1.0, 0.78, 0.52) : day ? new THREE.Color(1.0, 0.97, 0.92) : new THREE.Color(0xfff3e2));
    sun.intensity = golden ? 5.5 : day ? 4.2 : 3.0;
    // Seen from a higher sun, the bridge's shadow spreads across a wider strip.
    Object.assign(sun.shadow.camera, golden ? goldenShadowBox : { left: -160, right: 160, top: 160, bottom: -160, near: 50, far: 900 });
    sun.shadow.camera.updateProjectionMatrix();
    fill.color.set(golden ? new THREE.Color(0.65, 0.8, 1.0) : day ? new THREE.Color(0.7, 0.82, 1.0) : new THREE.Color(0xdfe8ff));
    fill.intensity = golden ? 0.45 : day ? 0.7 : 0.4;
    (water.material as THREE.MeshStandardMaterial).color.set(day ? new THREE.Color(0.01, 0.04, 0.06) : new THREE.Color(0.004, 0.02, 0.032));
  }
  setBackdrop('golden');

  let shadowsOn = true;
  let glass = false;
  let groundShown = true;
  return {
    backdrops: ['studio', 'sky', 'golden'] as Backdrop[],
    setBackdrop,
    get backdrop() {
      return current;
    },
    update(camera: THREE.Camera, dt = 0) {
      sky.position.copy(camera.position);
      waveTime.value += dt;
    },
    /** Shadows and texture filtering for the loaded model. */
    prepareModel(model: THREE.Object3D) {
      const maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
      model.traverse(o => {
        const mesh = o as THREE.Mesh;
        if (!mesh.isMesh) return;
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        for (const m of [mesh.material].flat() as THREE.MeshStandardMaterial[]) {
          for (const t of [m.map, m.normalMap, m.roughnessMap]) if (t) t.anisotropy = maxAniso;
        }
      });
    },
    /** X-ray shows the bridge alone, on the dark: glass is hard to see against the water. */
    setGlass(on: boolean) {
      glass = on;
      water.visible = groundShown && !glass;
    },
    /** The water is the bay's ground. */
    setGround(show: boolean) {
      groundShown = show;
      water.visible = groundShown && !glass;
    },
    groundLevel: () => (glass ? null : 0),
    /** X-ray parts are see-through, so they shouldn't throw shadows. */
    setShadows(on: boolean) {
      if (on === shadowsOn) return;
      shadowsOn = on;
      sun.castShadow = on;
    },
  };
}

/** A tileable normal map of wind-driven ripples, made from waves with whole-number wavelengths. */
function makeWaterNormals(size = 256) {
  const height = new Float32Array(size * size);
  let seed = 7;
  const rand = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let i = 0; i < 70; i++) {
    // Mostly from the west (the Pacific), with some spread.
    const angle = (rand() - 0.5) * 2.2;
    const k = 2 + Math.floor(rand() * rand() * 28);
    const kx = Math.round(Math.cos(angle) * k);
    const ky = Math.round(Math.sin(angle) * k);
    if (!kx && !ky) continue;
    const amp = 1 / Math.pow(Math.hypot(kx, ky), 1.3);
    const phase = rand() * Math.PI * 2;
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        height[y * size + x] += amp * Math.sin((2 * Math.PI * (kx * x + ky * y)) / size + phase);
      }
    }
  }
  const data = new Uint8Array(size * size * 4);
  const at = (x: number, y: number) => height[((y + size) % size) * size + ((x + size) % size)];
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = (at(x + 1, y) - at(x - 1, y)) * 6;
      const dy = (at(x, y + 1) - at(x, y - 1)) * 6;
      const len = Math.hypot(dx, dy, 1);
      const i = (y * size + x) * 4;
      data[i] = ((-dx / len) * 0.5 + 0.5) * 255;
      data[i + 1] = ((-dy / len) * 0.5 + 0.5) * 255;
      data[i + 2] = ((1 / len) * 0.5 + 0.5) * 255;
      data[i + 3] = 255;
    }
  }
  const tex = new THREE.DataTexture(data, size, size);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.needsUpdate = true;
  return tex;
}
