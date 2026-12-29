# Adding a model

Each model is one folder in `models/`. The folder name is its web address: `models/space-shuttle/` becomes `/models/space-shuttle/`.

```
models/<slug>/
  exhibit.md           page content: facts, specs, parts, hotspots, story
  <slug>.blend         the Blender source
  web/model.glb        exported by scripts/export_web.py (uncompressed; the site compresses it)
  renders/card.jpg     4:3 golden-hour render for the home page card
  renders/hero.jpg     wide golden-hour render for the page header and link previews
  thumbnails.json      the card and hero cameras for tools/render-thumbnails.py
  scripts/             export and render scripts
  timeline.json        optional: phases for the Timeline mode
  clockwork.json       optional: how the wheels of a running clock turn
  history.json         optional: milestones for the History mode, told with photos instead of the 3D model
  photos/              optional: photos for the timeline or history, with photos/CREDITS.md
  drawings/            optional: our own drawings for the history, such as track maps
```

## Steps

1. **Start the folder.** `npm run new-model -- <slug> "<Title>"` copies `models/_template/`. For a model already on the list (such as `space-shuttle`), it keeps the existing `exhibit.md` and adds the rest.
2. **Research.** Collect dates, dimensions, records and reference images, with a source for each fact. Check the licensing notes below.
3. **Model in Blender**, following the naming convention below, so the site can find parts and hotspots.
4. **Export** with `scripts/export_web.py`, and render `card.jpg` and `hero.jpg` with the museum's shared golden-hour look: list the two cameras in `thumbnails.json` (copy the MP4/4's or the Shuttle's) and run `python -c "exec(open('tools/render-thumbnails.py').read())" -- <slug>` from the repository root. Keep the model in the right half of the hero (a negative `shift`), clear of the home page headline. Add `fog` for a low fog bank, as the Golden Gate does. In Explore, every model gets the Studio, Blue sky and Golden hour backdrops; it starts in the look its `environment` gives it. For a tall model, put the card camera far back with a narrow `fov` and the sun within about 45 degrees of the view, or the sky turns out blue.
5. **Write `exhibit.md`**: specs, parts, hotspots, facts, the story and sources. Set `status: published` and `added` (the day it opens, e.g. `2026-12-24`) when it is ready to show. Then run `npm run readme`, which updates the Models table in the README; do the same after any change to a title, `status`, `order` or the tabs. GitHub Actions fails its README check if the table is out of date.
6. **Preview** with `npm run dev` and open the address it prints. Check every mode on a phone-sized window too, and on a real iPhone once it is live: a desktop browser does not run out of texture memory the way an iPhone does. When a model's textures decode to more than 100 MB, the asset step also writes `model-phone.glb` with smaller textures, and phones and tablets load that one.
7. **Open a pull request.** GitHub Actions builds the site; after merging to `main` it is published.

`status` controls where a model appears: `planned` and `workshop` show a "coming" card on the home page and on Through time, and `published` gets its own exhibit page. `added` puts the newest exhibit first on the home page: it holds the top spot as "Latest exhibit" for 30 days, then the open exhibits take weekly turns there as "Featured exhibit". `order` sets the build order of planned and workshop models on the home page (1 is next); the first three planned models say "Up next" on their cards. Until a model has a `card` render, its card shows a line drawing from `src/lib/sketches.ts`, keyed by folder name.

## Naming convention in Blender

The viewer finds objects by the start of their names, so name objects by part:

| Prefix | Use | Example |
| --- | --- | --- |
| `<Part>_` | One prefix per part in the Inside view | `Cable_Main_West`, `Tower_South_02_Tier1` |
| `Env_` | Scenery (terrain, ground), usually hidden in Inside. List it in `ground: [Env_]` to add a button that hides the ground, so people can look at the model from below. Add any Timeline ground (a pad, a lakebed) and anything that stands on the ground and is not part of the model (a launching rail) to the same list. While a ground shows, the camera stays above it; while it is hidden, the model turns freely. Set `groundLevel` if the ground is not at height 0, and name any hills in `terrain`, so the camera stays above those too. `groundColor` tints the outdoor backdrops' ground to match. `goldenStretch: 2` carries the Golden hour colors higher, for a tall model that would stand against the blue upper sky | `Env_Marin_Headlands_North` |
| `Prop_` | Construction props, shown only in Timeline | `Prop_Creeper_Crane_South` |

In `exhibit.md`, each part lists its prefixes (`match: [Cable_Main, Cable_Bands]`) and each hotspot names one object. The numbered marker sits at the center of that object's bounding box; if that point is off the part or crowds another marker, add an empty in Blender and name it in the hotspot's `marker` field, or give `marker` a point `[x, y, z]` in the viewer's axes (Y up: Blender's x, z, -y).

Clicking a hotspot frames its object from wherever the visitor is looking, which can put the camera behind something else. When it does, give the hotspot a `view` (camera `position` and `target`, in the same axes). `moves` sets moving parts while the hotspot is selected, such as `{ Bodywork: "Off" }` for an engine under a cover, and puts them back afterwards. Parts take a `view` too, and `glass` lists the prefixes in a part that X-ray shows as glass, for a shell with something inside it. Click every hotspot and part from the starting view, and again with each moving part moved, before publishing.

If people can't tell which end is the front, add `tags`: words pinned to the model when Explore opens (`{ label: Front, object: ..., at: [x, y, z], main: true }`). They move with their object, and the Labels button turns them off. A hotspot can also take an `arrow` (`from` and `to`, in the viewer's axes) that lies in the scene while it is selected, and a `figure`, a small drawing under its text. The Wright Flyer uses all three.

If an exhibit holds more than one thing to look at, one at a time (a rocket, and the lander it carried), list them under `scenes`. The viewer then shows a switch at the top left. Each scene has a `name`, a `hide` list of object-name prefixes to leave out, and optionally its own `view`, `section` and `backdrop: space` (a black sky, for the Moon). Give every hotspot, part, tag and moving part a `scene` with that name; the build stops if one is missing. The Saturn V uses this.

A model only gets an Inside view if it has real interiors: model the crew cabin, the fuel tanks, the chambers.

## Moving parts

Parts that move (doors, an arm, landing gear, control surfaces) can get buttons in Explore. Each entry in `moving` names the objects it moves, its states and one Blender frame per state; the button replays the animation from where the part is to that state's frame, so linked parts move in the order they were animated. `rest` is the state the finished model shows (default the first). `needs` names a part that must move first, such as the doors before the robot arm. `reveal` shows a hidden `Prop_` only away from rest (a drag chute). `conceal` does the opposite: it hides its objects away from rest, such as a wing's fabric, and needs no animation (use `frames: [1, 2]`). `view` is a camera for a part that travels, such as a takeoff: the viewer goes there when the part leaves its rest state. `loop` is for wheels and rotors: the second state repeats the animation between the two frames until the visitor picks the first, and the part then coasts to a stop. Key exactly one full turn, at an even speed. Shape keys work too, for things that bend: the Wright Flyer's wings warp with one shape key per object.

Motions that the timeline shouldn't show go after its last frame. The shuttle keys them from frame 730 to 750 in `animate.py`, on hinge empties that `build_model.py` puts on each hinge line:

```yaml
moving:
  - { name: Payload bay doors, states: [Closed, Open], objects: [Doors_], frames: [360, 400] }
  - { name: Robot arm, states: [Stowed, Raised], objects: [Arm_], frames: [400, 445], needs: Payload bay doors }
  - { name: Elevons, states: [Up, Level, Down], rest: 1, objects: [Elevon_Hinge_], frames: [730, 740, 750] }
```

## A running clock

`clockwork: true` in `exhibit.md` lets a clock run by itself, from the time of day instead of from Blender animation. Big Ben's Clock uses it. The model's build script writes `clockwork.json` next to the blend file:

- `spin`: every turning object, the train that drives it (`going`, `strike` or `quarter`), its turns for one unit of that train, and its axis in the viewer's axes. A unit is an hour, one blow of the hour bell, or one step of the chimes. Work the turns out from tooth counts, with a minus for clockwise.
- `pendulum`, `hour` and `quarters`: the pendulum with its two gravity arms, and the levers and hammers, with how far each one lifts in degrees.

Put the origin of each part, or of an empty that holds it, on its axle. Explore then gets the panel "The clock" (London time, 60× faster, and buttons that ring the next quarter or hour) and a sound button. The sound is off until a visitor turns it on or rings the bells, and it is made in the browser from the bells' notes, so there is no recording to license. In `timeline.json`, give a phase `"clock": { "at": "11:59:35" }` to start the clock at that time (`speed` is optional). The code is `src/scripts/viewer/clockwork.ts`; its bells and its London time are Big Ben's, so another clock would need those made into settings.

## File sizes

The build compresses each GLB with Meshopt (the Golden Gate Bridge, with its textures, goes from 9.9 MB to 4.1 MB; JPEG textures pass through as they are) and warns above 25 MB. GitHub Pages allows a 1 GB site, so the collection has plenty of room. If it ever outgrows that, host the GLB files on object storage such as Cloudflare R2.

## Historical photos

A timeline phase can show a real photo next to its render: add a `photo` entry to the phase in `timeline.json` with `file`, `label` (the toggle button, such as "1934 photo"), `caption`, `credit`, `source` and `url`. The page shows the credit and links the source.

A phase can also set `backdrop: "space"` for a black sky, or `"sky"` for a blue one over the story's own sea or land; when a `space` step follows a `sky` one, the sky fades to black. For smoke, name lumps `Prop_Smoke_01`, `Prop_Smoke_02` and so on, and animate their place and size: the viewer draws each one as a soft cloud (a material called `Smoke_Warm` is lit more by the fire). If the story takes the model apart, add `finished` at the top level of `timeline.json`: the frame that shows the whole model, for Explore and Inside. Without it they use the last frame. `end` is the frame where the last phase stops (721 if left out: nine phases of 80 frames). In `visibility`, an object that leaves and comes back takes more pairs of frames: `["Rocket", 1, 721, 1041, null]`. Give a phase a `phoneView` (`position` and `target`, like `view`) when its scene is too wide for a phone held upright.

Use only photos you can show freely: works of the US federal government (National Archives, Library of Congress items marked "no known restrictions", Army, Navy, National Park Service staff photos) or ones whose copyright has expired. Check the rights on the archive's own page, not only on a copy, and record each photo in `photos/CREDITS.md`.

## History

`history.json` adds a History tab, for models whose story is better told with photos than with a build sequence (see `models/mclaren-mp4-4/history.json`). It holds `milestones`, each with `when` and `short` (the button in the strip), `date`, `title`, `text`, `points` and one or more `pictures`. The build checks every field, listed in `src/content.config.ts`.

Each picture has a `file`, `label`, `alt`, `caption` and `credit`. Photos also need a `license` and a `url`:

- History photos can be public domain, CC0, CC BY or CC BY-SA. The page prints the photographer and links the license. Don't use NC or ND licenses, or a photo with an agency's name on it.
- If you crop or edit a photo, say so in `changes`.
- When a photo is from another day or year than the milestone, say so in the caption.
- For a drawing adapted from someone's work, name them in `basedOn` and keep the license that their work asks for. Leave out `license` for drawings that are entirely our own.

## Licensing

Real landmarks and machines are fine to model. Leave off trademarked logos and airline liveries, and check NASA's guidelines before showing the NASA insignia. Fictional designs (for example the Millennium Falcon) are owned by their studios: keep them in a clearly labelled fan section, without downloads, or design an original.
