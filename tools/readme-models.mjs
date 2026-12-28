// Write the Models table in README.md from models/*/exhibit.md, so it matches the site.
//   npm run readme            rewrite the table
//   npm run readme -- --check fail if the table is out of date (GitHub Actions runs this)
// Uses only Node's own modules, so the check needs no npm install.
import { existsSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const readme = path.join(root, 'README.md');
const SITE = 'https://blueplanet-ai.github.io/blueprint-museum/models';
const START = '<!-- models:start (written by `npm run readme`, do not edit by hand) -->';
const END = '<!-- models:end -->';

/** The one-line fields at the top level of exhibit.md. Lists and nested fields come back as ''. */
function readExhibit(slug) {
  const text = readFileSync(path.join(root, 'models', slug, 'exhibit.md'), 'utf8').replace(/\r\n/g, '\n');
  const block = text.match(/^---\n([\s\S]*?)\n---/)?.[1];
  if (block === undefined) throw new Error(`models/${slug}/exhibit.md has no --- block at the top`);
  const fields = {};
  for (const [, key, raw] of block.matchAll(/^(\w+):(.*)$/gm)) {
    const value = raw.trim();
    const quoted = value.match(/^"(?:[^"\\]|\\.)*"/)?.[0];
    const single = value.match(/^'((?:[^']|'')*)'/)?.[1];
    fields[key] = quoted ? JSON.parse(quoted) : single !== undefined ? single.replaceAll("''", "'") : value.replace(/(^|\s)#.*$/, '').trim();
  }
  for (const key of ['title', 'status']) if (!fields[key]) throw new Error(`models/${slug}/exhibit.md has no ${key}`);
  return { slug, ...fields };
}

const models = readdirSync(path.join(root, 'models'))
  .filter(slug => !slug.startsWith('_') && existsSync(path.join(root, 'models', slug, 'exhibit.md')))
  .map(readExhibit);
const cell = text => text.replaceAll('|', '\\|');
const folder = slug => `[\`models/${slug}\`](./models/${slug}/)`;
const byOrder = (a, b) => (Number(a.order) || Infinity) - (Number(b.order) || Infinity) || a.slug.localeCompare(b.slug);

// The same tabs the exhibit page shows (src/pages/models/[slug].astro).
const tabs = m => [
  'Explore',
  'parts' in m && m.parts !== '[]' && 'Inside',
  m.timeline === 'true' && 'Timeline',
  existsSync(path.join(root, 'models', m.slug, 'history.json')) && 'History',
].filter(Boolean).join(', ');

const open = models.filter(m => m.status === 'published').sort((a, b) => (a.added ?? '').localeCompare(b.added ?? '') || a.slug.localeCompare(b.slug));
const workshop = models.filter(m => m.status === 'workshop').sort(byOrder);
const planned = models.filter(m => m.status === 'planned').sort(byOrder);

const table = [
  '| Model | Status | Folder |',
  '| :--- | :--- | :--- |',
  ...open.map(m => `| [${cell(m.title)}](${SITE}/${m.slug}/) | Open: ${tabs(m)} | ${folder(m.slug)} |`),
  ...workshop.map(m => `| ${cell(m.title)} | In the workshop | ${folder(m.slug)} |`),
  ...(planned.length ? [`| ${planned.map(m => cell(m.title)).join(', ')} | Planned | [\`models/\`](./models/) |`] : []),
].join('\n');

const before = readFileSync(readme, 'utf8');
const from = before.indexOf(START);
const to = before.indexOf(END);
if (from < 0 || to < from) throw new Error(`README.md needs the lines "${START}" and "${END}" around the Models table`);
const after = `${before.slice(0, from)}${START}\n${table}\n${before.slice(to)}`;

if (after === before) {
  console.log('The Models table in README.md is up to date.');
} else if (process.argv.includes('--check')) {
  console.error(`The Models table in README.md does not match models/. Run "npm run readme" and commit README.md. It should be:\n\n${table}`);
  process.exit(1);
} else {
  writeFileSync(readme, after);
  console.log('Updated the Models table in README.md.');
}
