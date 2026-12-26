// Copies each model's web files into public/models/<slug>/ for the site, compressing GLB files.
//
//   models/<slug>/web/*.glb   -> public/models/<slug>/*.glb   (Meshopt-compressed)
//   models/<slug>/renders/*   -> public/models/<slug>/renders/*
//   models/<slug>/photos/*.jpg -> public/models/<slug>/photos/*.jpg  (historical photos for the timeline or history)
//   models/<slug>/drawings/*  -> public/models/<slug>/drawings/*  (our own drawings for the history)
//   models/<slug>/timeline.json -> public/models/<slug>/timeline.json
//   models/<slug>/clockwork.json -> public/models/<slug>/clockwork.json  (a running clock's wheels)
//
// A GLB whose textures need more memory than a phone can spare also gets a lighter copy, <name>-phone.glb,
// which the viewer loads on touch screens. iPhones draw textures black once they run out of texture memory.
//
// Compressed files are cached: a GLB is only re-compressed when its source (or this script) is newer.
import { readdir, mkdir, copyFile, rm, stat } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, weld } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import sharp from 'sharp';

const SCRIPT = new URL(import.meta.url).pathname;
const ROOT = path.resolve(path.dirname(SCRIPT), '..');
const MODELS = path.join(ROOT, 'models');
const OUT = path.join(ROOT, 'public', 'models');
const MAX_GLB_MB = 25;
const PHONE_TEXTURE_MB = 100; // decoded, with mipmaps

const newer = async (src, dst) => !existsSync(dst) || (await stat(src)).mtimeMs > (await stat(dst)).mtimeMs;

async function copyDir(src, dst) {
  if (!existsSync(src)) return;
  await mkdir(dst, { recursive: true });
  for (const name of await readdir(src)) {
    if (name.startsWith('.')) continue;
    const s = path.join(src, name);
    if ((await stat(s)).isFile() && await newer(s, path.join(dst, name))) await copyFile(s, path.join(dst, name));
  }
}

/** Memory a texture takes on the graphics chip: 4 bytes a pixel, plus a third for its smaller copies. */
const textureMB = ({ w, h }) => (w * h * 4 * 4) / 3 / 1e6;
const totalMB = list => list.reduce((sum, t) => sum + textureMB(t), 0);

/** Shrink a document's textures to fit a phone. Returns the memory before and after, or null if it already fits. */
async function shrinkTextures(doc) {
  const list = doc.getRoot().listTextures().map(texture => {
    const [w, h] = texture.getSize();
    return { texture, w, h, full: w * h };
  });
  const before = totalMB(list);
  if (before <= PHONE_TEXTURE_MB) return null;
  const halve = t => { t.w = Math.ceil(t.w / 2); t.h = Math.ceil(t.h / 2); };
  // Halve the largest until all fit. Between equals, the one that was drawn larger keeps its detail longer.
  while (totalMB(list) > PHONE_TEXTURE_MB) halve(list.reduce((a, b) => (b.w * b.h - a.w * a.h || a.full - b.full) > 0 ? b : a));
  for (const { texture, w, h, full } of list) {
    if (w * h === full) continue;
    const image = sharp(texture.getImage()).resize(w, h, { fit: 'fill' });
    texture.setImage(await (texture.getMimeType() === 'image/png' ? image.png() : image.jpeg({ quality: 88, chromaSubsampling: '4:4:4' })).toBuffer());
  }
  return [before, totalMB(list)];
}

await MeshoptEncoder.ready;
await MeshoptDecoder.ready;
const io = new NodeIO()
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });

for (const slug of await readdir(MODELS)) {
  const dir = path.join(MODELS, slug);
  if (slug.startsWith('_') || !(await stat(dir)).isDirectory()) continue;
  const out = path.join(OUT, slug);
  await mkdir(out, { recursive: true });

  await copyDir(path.join(dir, 'renders'), path.join(out, 'renders'));
  await copyDir(path.join(dir, 'photos'), path.join(out, 'photos'));
  await copyDir(path.join(dir, 'drawings'), path.join(out, 'drawings'));
  for (const name of ['timeline.json', 'clockwork.json']) {
    const file = path.join(dir, name);
    if (existsSync(file) && await newer(file, path.join(out, name))) await copyFile(file, path.join(out, name));
  }

  const web = path.join(dir, 'web');
  if (!existsSync(web)) continue;
  for (const name of await readdir(web)) {
    if (!name.endsWith('.glb')) continue;
    const src = path.join(web, name);
    const dst = path.join(out, name);
    const phone = dst.replace(/\.glb$/, '-phone.glb');
    if (!(await newer(src, dst)) && !(await newer(SCRIPT, dst))) continue;
    const doc = await io.read(src);
    // Object names are kept: the viewer finds parts, hotspots and timeline objects by name.
    await doc.transform(dedup(), prune({ keepLeaves: true }), weld(), meshopt({ encoder: MeshoptEncoder, level: 'medium' }));
    await io.write(dst, doc);
    const [before, after] = [(await stat(src)).size, (await stat(dst)).size].map(b => (b / 1e6).toFixed(1));
    console.log(`${slug}/${name}: ${before} MB -> ${after} MB`);
    if (after > MAX_GLB_MB) console.warn(`  warning: over ${MAX_GLB_MB} MB; consider hosting it outside GitHub Pages`);
    const shrunk = await shrinkTextures(doc);
    if (shrunk) {
      await io.write(phone, doc);
      console.log(`${slug}/${path.basename(phone)}: textures ${shrunk.map(mb => mb.toFixed(0)).join(' MB -> ')} MB in memory, file ${((await stat(phone)).size / 1e6).toFixed(1)} MB`);
    } else {
      await rm(phone, { force: true });
    }
  }
}
