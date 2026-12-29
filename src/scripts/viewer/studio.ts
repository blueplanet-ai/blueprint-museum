import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { BLUE_SKY, GOLDEN_SKY, THIN_AIR, setSky, skyMaterial, type Backdrop, type SkyPreset } from './sky';

const SKY_FADE = 2.4; // seconds
const LANDSCAPE = 110; // meters

/**
 * The default setting: a dark studio with soft room reflections and a warm key light, plus the
 * shared outdoor backdrops (Blue sky, Golden hour), which put the model under a sky with the sun as
 * the key light and a ground reaching to the horizon. Space is a black sky with a hard white sun, for
 * exhibits and timeline phases that leave the Earth. Models use it unless exhibit.md sets
 * another `environment`.
 */
export function addStudioEnvironment(scene: THREE.Scene, renderer: THREE.WebGLRenderer, groundColor = '#a39279', goldenStretch = 1) {
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  const pmrem = new THREE.PMREMGenerator(renderer);
  const roomEnv = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  const STUDIO_BG = new THREE.Color('#12151c');

  // A warm key light that casts soft shadows. It and its shadow box follow the point the camera
  // looks at, so shadows stay sharp wherever the model is (the timeline moves it a long way).
  const key = new THREE.DirectionalLight(0xfff3e2, 2.6);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.bias = -0.0004;
  key.shadow.normalBias = 0.04;
  key.shadow.radius = 3;
  const fill = new THREE.HemisphereLight(0xdfe8ff, 0x3a342c, 0.35);
  scene.add(key, key.target, fill);
  const SPACE_BG = new THREE.Color('#020306');
  const SPACE_SUN = new THREE.Vector3(0.72, 0.5, 0.48).normalize();
  const STUDIO_KEY = new THREE.Vector3(3, 5, 4).normalize();
  let keyDirection = STUDIO_KEY;

  // Outdoors: a sky dome around the camera and a plain ground out to the horizon.
  const skyMat = skyMaterial(GOLDEN_SKY);
  const sky = new THREE.Mesh(new THREE.SphereGeometry(3000, 32, 32), skyMat);
  sky.visible = false;
  const groundMat = new THREE.MeshStandardMaterial({ color: groundColor, roughness: 1 });
  const ground = new THREE.Mesh(new THREE.CircleGeometry(2800, 64), groundMat);
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  ground.visible = false;
  scene.add(sky, ground);
  let groundShown = true;

  const skyEnv = new Map<SkyPreset, THREE.Texture>();
  const stretchOf = (preset: SkyPreset) => (preset === GOLDEN_SKY ? goldenStretch : 1);
  function envFor(preset: SkyPreset) {
    let tex = skyEnv.get(preset);
    if (!tex) {
      const s = new THREE.Scene();
      s.add(new THREE.Mesh(new THREE.SphereGeometry(100, 32, 32), skyMaterial(preset, stretchOf(preset))));
      const g = new THREE.Mesh(new THREE.CircleGeometry(90, 32), new THREE.MeshBasicMaterial({ color: groundMat.color }));
      g.rotation.x = -Math.PI / 2;
      g.position.y = -0.5;
      s.add(g);
      tex = pmrem.fromScene(s, 0.02, 0.1, 400).texture;
      skyEnv.set(preset, tex);
    }
    return tex;
  }

  let fading = 0; // seconds of blue sky left after a climb out of it
  let current: Backdrop = 'studio';
  let shadowHalf = 35;
  function shadowBox(half: number) {
    Object.assign(key.shadow.camera, { left: -half, bottom: -half, right: half, top: half, near: 1, far: half * 6 });
    key.shadow.camera.updateProjectionMatrix();
  }

  function setBackdrop(name: Backdrop) {
    current = name;
    shadowBox(shadowHalf);
    fading = 0;
    skyMat.uniforms.light.value = 1;
    const outdoor = name === 'sky' || name === 'golden';
    sky.visible = outdoor;
    ground.visible = outdoor && groundShown;
    if (!outdoor) {
      const space = name === 'space';
      scene.background = space ? SPACE_BG : STUDIO_BG;
      scene.environment = roomEnv;
      scene.environmentIntensity = space ? 0.3 : 1;
      scene.fog = null;
      renderer.toneMapping = THREE.AgXToneMapping;
      keyDirection = space ? SPACE_SUN : STUDIO_KEY;
      key.color.set(space ? 0xffffff : 0xfff3e2);
      key.intensity = space ? 3.1 : 2.6;
      fill.color.set(0xdfe8ff);
      fill.groundColor.set(0x3a342c);
      fill.intensity = space ? 0.2 : 0.35;
      return;
    }
    const golden = name === 'golden';
    const preset = golden ? GOLDEN_SKY : BLUE_SKY;
    setSky(skyMat, preset, stretchOf(preset));
    scene.background = null;
    scene.environment = envFor(preset);
    scene.environmentIntensity = 1;
    scene.fog = golden
      ? new THREE.Fog(new THREE.Color(0.96, 0.66, 0.44), 120, 1500) // the ground melts into the horizon
      : new THREE.Fog(new THREE.Color(0.82, 0.87, 0.94), 150, 1800);
    renderer.toneMapping = THREE.NeutralToneMapping; // keeps the sky's colours true
    keyDirection = preset.sun;
    key.color.set(golden ? 0xffc58a : 0xfff8ee);
    key.intensity = golden ? 3.4 : 3.0;
    fill.color.set(golden ? 0x9fbce8 : 0xb8d4ff);
    fill.groundColor.set(golden ? 0x6a5a48 : 0x6b6558);
    fill.intensity = golden ? 0.7 : 0.9;
  }

  return {
    backdrops: ['studio', 'sky', 'golden', 'space'] as Backdrop[],
    setBackdrop,
    get backdrop() {
      return current;
    },
    /** After changing to Space: let the blue sky of before darken to black. */
    fadeSky() {
      setSky(skyMat, THIN_AIR);
      fading = SKY_FADE;
      sky.visible = true;
    },
    /** Shadows and a shadow box sized to the model (at least 20 m, at most 70 m across). */
    prepareModel(model: THREE.Object3D) {
      model.traverse(o => {
        const m = o as THREE.Mesh;
        if (!m.isMesh) return;
        m.receiveShadow = true;
        m.castShadow = ![m.material].flat().some(k => k.transparent && k.opacity < 1); // flames and glass cast none
      });
      const size = new THREE.Box3().setFromObject(model).getSize(new THREE.Vector3());
      this.fitShadows(THREE.MathUtils.clamp(Math.max(size.x, size.z) * 0.35, 10, 35));
    },
    /** The shadow box reaches this far around the point the camera looks at, in meters. */
    fitShadows(half: number) {
      shadowHalf = half;
      shadowBox(half);
    },
    /** Shadows over a whole landscape, until the next backdrop: the story's outdoor steps. */
    widenShadows() {
      shadowBox(LANDSCAPE);
    },
    /** Put the outdoor ground just under the model as shown in Explore. */
    fitScene(box: THREE.Box3) {
      const c = box.getCenter(new THREE.Vector3());
      ground.position.set(c.x, box.min.y - 0.05, c.z);
    },
    setGround(show: boolean) {
      groundShown = show;
      ground.visible = show && (current === 'sky' || current === 'golden');
    },
    groundLevel: () => (current === 'sky' || current === 'golden' ? ground.position.y : null),
    setShadows(on: boolean) {
      key.castShadow = on; // the see-through X-ray parts shouldn't cast shadows
    },
    update(camera: THREE.Camera, dt = 0, target?: THREE.Vector3) {
      sky.position.copy(camera.position);
      if (fading > 0) {
        fading = Math.max(0, fading - dt);
        skyMat.uniforms.light.value = (fading / SKY_FADE) ** 1.5;
        sky.visible = fading > 0;
      }
      if (target) {
        key.target.position.copy(target);
        key.position.copy(target).addScaledVector(keyDirection, key.shadow.camera.far / 2);
      }
    },
  };
}
