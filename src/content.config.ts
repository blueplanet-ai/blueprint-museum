import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';
import { categories } from './site.config';

const vec3 = z.tuple([z.number(), z.number(), z.number()]);
const view = z.object({ position: vec3, target: vec3 });
const section = z.object({
  axis: z.enum(['x', 'y', 'z']).optional(), // default: the model's longer horizontal axis
  start: z.number().min(0).max(1).optional(), // where the slider starts, 0 to 1
  camera: view.optional(), // camera relative to the cut: offsets from the point on the axis where the cut is
});
const inScene = z.string().optional(); // the name of the scene it belongs to, in an exhibit with `scenes`

// One exhibit per folder: models/<slug>/exhibit.md. The folder name is the page's URL.
const models = defineCollection({
  loader: glob({
    pattern: ['*/exhibit.md', '!_*/**'],
    base: './models',
    generateId: ({ entry }) => entry.split('/')[0],
  }),
  schema: z.object({
    title: z.string(),
    category: z.enum(Object.keys(categories) as [string, ...string[]]),
    // published: has a page. workshop: being built. planned: on the list.
    status: z.enum(['published', 'workshop', 'planned']),
    added: z.coerce.date().optional(), // the day it was published; the home page shows the newest exhibit first
    order: z.number().optional(), // build order for workshop and planned models: 1 is next
    year: z.string(), // shown as written, e.g. "1933–1937" or "c. 2560 BC"
    sortYear: z.number(), // places the model on the Through time line; negative for BC
    place: z.string().optional(),
    summary: z.string(),
    card: z.string().optional(), // image file in renders/, for the home page card
    hero: z.string().optional(), // image file in renders/, for the exhibit header and share previews
    model: z.string().optional(), // GLB file name in web/
    timeline: z.boolean().default(false), // uses timeline.json for the Timeline mode
    clockwork: z.boolean().default(false), // a running clock: clockwork.json says how its wheels, hammers and hands move
    scale: z.string().optional(),
    environment: z.enum(['studio', 'bay', 'showroom']).default('studio'), // showroom: studio lights and a backdrop picker, for cars
    // Inside > Section: a cross-section that slides along the model's length.
    section: section.optional(),
    view: view.optional(), // starting camera
    // Two or more objects in one exhibit, such as a rocket and the lander it carried: a switch in Explore and
    // Inside shows one at a time. Hotspots, parts, tags and moving parts with a `scene` belong to that one.
    scenes: z
      .array(
        z.object({
          name: z.string(), // the button
          hide: z.array(z.string()), // object-name prefixes hidden while this scene is chosen
          view: view.optional(), // its starting camera; default: frame what it shows
          section: section.optional(), // default: the exhibit's
          backdrop: z.literal('space').optional(), // opens under a black sky, with a "Space" backdrop to pick again
        }),
      )
      .refine(s => s.length !== 1, { message: 'scenes: list at least two' })
      .default([]),
    hide: z.array(z.string()).default([]), // object-name prefixes hidden outside Timeline mode
    insideHide: z.array(z.string()).default([]), // also hidden in Inside mode
    ground: z.array(z.string()).default([]), // object-name prefixes the "ground" button can hide, to see underneath
    groundLevel: z.number().default(0), // the height of that ground; the camera stays above it while it shows
    terrain: z.array(z.string()).default([]), // those of the ground objects that are hills, for the camera to stay above too
    groundColor: z.string().regex(/^#[0-9a-f]{6}$/).optional(), // studio environment: the outdoor backdrops' ground, to match the model's own
    goldenStretch: z.number().min(1).max(4).optional(), // studio environment: carry the Golden hour colors this many times higher, for a tall model
    // Words pinned to the model in Explore from the start, such as Front and Back when that is not obvious.
    tags: z
      .array(
        z.object({
          label: z.string(),
          object: z.string(), // the tag moves with this object
          at: vec3, // where it points, in viewer space with the parts at rest
          main: z.boolean().optional(), // drawn in the accent color
          scene: inScene,
        }),
      )
      .default([]),
    // Parts the visitor can move in Explore. Each replays the model's animation of the named
    // objects to the Blender frame of the chosen state (see src/scripts/viewer/moving.ts).
    moving: z
      .array(
        z
          .object({
            name: z.string(),
            states: z.array(z.string()).min(2), // button labels, e.g. [Closed, Open]
            frames: z.array(z.number()).min(2), // one Blender frame per state
            rest: z.number().int().optional(), // the state the finished model shows (default the first)
            objects: z.array(z.string()), // object-name prefixes
            loop: z.boolean().optional(), // keeps repeating frames[0] to frames[1] in the second state (rolling wheels)
            reveal: z.boolean().optional(), // hidden in Explore, shown away from rest (e.g. a Prop_ chute)
            conceal: z.boolean().optional(), // shown at rest, hidden in the other state (e.g. a wing's fabric)
            view: view.optional(), // the camera away from rest, for a part that travels (a takeoff)
            needs: z.string().optional(), // name of a part that must move out of rest first
            scene: inScene,
          })
          .refine(m => m.states.length === m.frames.length, { message: 'moving: one frame per state' })
          .refine(m => !m.loop || (m.frames.length === 2 && m.frames[1] > m.frames[0] && !m.rest), { message: 'moving: a loop has two states, the still one first' }),
      )
      .default([]),
    specs: z.array(z.object({ label: z.string(), value: z.string() })).default([]),
    facts: z.array(z.string()).default([]),
    parts: z
      .array(
        z.object({
          name: z.string(),
          note: z.string().optional(),
          match: z.array(z.string()), // object-name prefixes that make up this part
          glass: z.array(z.string()).default([]), // of those, the ones shown as glass in X-ray, to see what they enclose
          view: view.optional(), // X-ray camera; default: frame the whole part
          scene: inScene,
          // Optional inset close-up drawn in code, e.g. the cut end of a cable.
          closeup: z
            .object({
              kind: z.literal('strands'),
              strands: z.number(), // shown as hexagonal bundles: 7, 19, 37, 61 or 91
              wires: z.number(), // real wires per strand, for the caption
              caption: z.string(),
            })
            .optional(),
        }),
      )
      .default([]),
    hotspots: z
      .array(
        z.object({
          label: z.string(),
          text: z.string(),
          object: z.string(),
          marker: z.union([z.string(), vec3]).optional(), // where to pin the number: an empty in Blender, or a point in viewer space
          view: view.optional(), // camera for this point; default: frame the object from the current direction
          moves: z.record(z.string(), z.string()).optional(), // moving parts to set while it is selected, e.g. { Bodywork: "Off" }
          arrow: z.object({ from: vec3, to: vec3 }).optional(), // a flat arrow lying in the scene while this point is selected
          figure: z.object({ file: z.string(), alt: z.string() }).optional(), // a small drawing under the text, e.g. drawings/forward.svg
          scene: inScene,
        }),
      )
      .default([]),
    sources: z.array(z.object({ title: z.string(), url: z.string().url() })).default([]),
    downloads: z.boolean().default(true),
  })
    .superRefine((d, ctx) => {
      const names = d.scenes.map(s => s.name);
      for (const item of [...d.hotspots, ...d.parts, ...d.moving, ...d.tags]) {
        const label = 'label' in item ? item.label : item.name;
        if (names.length ? !names.includes(item.scene ?? '') : item.scene) {
          ctx.addIssue({ code: 'custom', message: `"${label}": scene should be ${names.length ? `one of ${names.join(', ')}` : 'left out, as the exhibit has no scenes'}` });
        }
      }
      if (d.status === 'published' && !d.added) ctx.addIssue({ code: 'custom', message: 'a published exhibit needs an `added` date, e.g. added: 2026-12-24' });
      for (const h of d.hotspots) for (const [name, state] of Object.entries(h.moves ?? {})) {
        if (!d.moving.find(m => m.name === name)?.states.includes(state)) {
          ctx.addIssue({ code: 'custom', message: `hotspot "${h.label}": no moving part "${name}" with a state "${state}"` });
        }
      }
    }),
});

// A photo history, for exhibits whose story is better told in pictures than by animating the model:
// models/<slug>/history.json. The page gets a History tab when the file exists.
const picture = z.object({
  file: z.string(), // under the model folder, e.g. photos/monza.jpg
  label: z.string(), // the toggle button when a milestone has more than one picture
  alt: z.string(),
  caption: z.string(),
  credit: z.string(), // photographer, or "Blueprint Museum" for our own drawings
  license: z.enum(['CC BY 2.0', 'CC BY 4.0', 'CC BY-SA 2.0', 'CC BY-SA 3.0', 'CC BY-SA 4.0', 'CC0', 'Public domain']).optional(), // leave out for our own drawings
  url: z.string().url().optional(), // where the source can be checked
  basedOn: z.string().optional(), // for a drawing traced from someone else's: who made the original
  changes: z.string().optional(), // what we changed, which Creative Commons licenses ask us to say
})
  .refine(p => !p.license || p.url, { message: 'history: a licensed picture needs its source url' });

const histories = defineCollection({
  loader: glob({
    pattern: ['*/history.json', '!_*/**'],
    base: './models',
    generateId: ({ entry }) => entry.split('/')[0],
  }),
  schema: z.object({
    milestones: z.array(
      z.object({
        when: z.string(), // on the milestone button, e.g. "May 15"
        short: z.string(), // on the milestone button, e.g. "Monaco"
        date: z.string(),
        title: z.string(),
        text: z.string(),
        points: z.array(z.string()).default([]),
        pictures: z.array(picture).min(1),
      }),
    ).min(1),
  }),
});

export const collections = { models, histories };
