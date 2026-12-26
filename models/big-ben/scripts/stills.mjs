// Take the timeline's pictures from the site's own viewer, with the clock running:
//
//     npm run dev        (in another terminal)
//     node models/big-ben/scripts/stills.mjs [address]
//
// Needs Playwright (npm install playwright, outside this repository's own packages).
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const { chromium } = createRequire(import.meta.url)('playwright');
const out = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'renders');
const address = process.argv[2] ?? 'http://localhost:4321/blueprint-museum/models/big-ben/';

const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: 1200, height: 760 }, deviceScaleFactor: 1.5, reducedMotion: 'reduce' });
await page.goto(address);
await page.waitForFunction(() => document.querySelector('[data-status]')?.hidden, null, { timeout: 180_000 });
await page.addStyleTag({ content: '[data-stage] > :not(canvas), astro-dev-toolbar { visibility: hidden !important; }' });
await page.click('[data-mode=timeline]');
const steps = page.locator('.milestones[data-milestones] .milestone');
for (let i = 0; i < await steps.count(); i++) {
  await steps.nth(i).click();
  await page.waitForTimeout(2500);
  await page.locator('[data-stage]').screenshot({ path: path.join(out, `phase${String(i + 1).padStart(2, '0')}.jpg`), type: 'jpeg', quality: 86 });
  console.log('phase', i + 1);
}
await browser.close();
