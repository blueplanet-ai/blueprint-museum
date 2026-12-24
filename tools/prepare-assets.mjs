// Copies each model's web files into public/models/<slug>/ for the site, compressing GLB files.
//
//   models/<slug>/web/*.glb   -> public/models/<slug>/*.glb   (Meshopt-compressed)
//   models/<slug>/renders/*   -> public/models/<slug>/renders/*
//   models/<slug>/photos/*.jpg -> public/models/<slug>/photos/*.jpg  (historical photos for the timeline or history)
//   models/<slug>/drawings/*  -> public/models/<slug>/drawings/*  (our own drawings for the history)
//   models/<slug>/timeline.json -> public/models/<slug>/timeline.json
//
// Compressed files are cached: a GLB is only re-compressed when its source is newer.
import { readdir, mkdir, copyFile, stat } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dedup, meshopt, prune, weld } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const MODELS = path.join(ROOT, 'models');
const OUT = path.join(ROOT, 'public', 'models');
const MAX_GLB_MB = 25;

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
  const timeline = path.join(dir, 'timeline.json');
  if (existsSync(timeline) && await newer(timeline, path.join(out, 'timeline.json'))) {
    await copyFile(timeline, path.join(out, 'timeline.json'));
  }

  const web = path.join(dir, 'web');
  if (!existsSync(web)) continue;
  for (const name of await readdir(web)) {
    if (!name.endsWith('.glb')) continue;
    const src = path.join(web, name);
    const dst = path.join(out, name);
    if (!(await newer(src, dst))) continue;
    const doc = await io.read(src);
    // Object names are kept: the viewer finds parts, hotspots and timeline objects by name.
    await doc.transform(dedup(), prune({ keepLeaves: true }), weld(), meshopt({ encoder: MeshoptEncoder, level: 'medium' }));
    await io.write(dst, doc);
    const [before, after] = [(await stat(src)).size, (await stat(dst)).size].map(b => (b / 1e6).toFixed(1));
    console.log(`${slug}/${name}: ${before} MB -> ${after} MB`);
    if (after > MAX_GLB_MB) console.warn(`  warning: over ${MAX_GLB_MB} MB; consider hosting it outside GitHub Pages`);
  }
}
