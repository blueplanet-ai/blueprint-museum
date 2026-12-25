# Space Shuttle Discovery (Blender)

A full-scale (`1 BU = 1 m`, Z-up) Blender model of the Space Shuttle orbiter Discovery (OV-103), with its crew cabin, payload bay, robot arm and engines, plus the external tank and boosters for the launch phases. An eight-phase animation follows Discovery from its 1983 rollout to its last landing in 2011.

![Space Shuttle](./renders/hero.jpg)

## Where the shape comes from

The orbiter's skin follows the Smithsonian's 3D scan of Discovery described below. Three scripts measured it into tables that `build_model.py` reads: [`scripts/measure_nose.py`](./scripts/measure_nose.py) (the nose and cabin), [`scripts/measure_body.py`](./scripts/measure_body.py) (the body, wing roots and tail pods) and [`scripts/measure_wing.py`](./scripts/measure_wing.py) (the wings farther out). The thrusters, cockpit windows and wheel wells are cut into that skin where the scan shows them.

Single dimensions, such as the edges of the tail, the engine bells and the landing gear, live in [`scripts/shapes.py`](./scripts/shapes.py), so they can be checked or corrected in one place. They come from the scan and from the Historic American Engineering Record's drawings of Discovery (HAER TX-116-A) and the launch stack (HAER TX-116, sheet 3), which are US government works copied on Wikimedia Commons. The drawings also set the coordinates and overall size. The center engine rests at its published angle of 16 degrees and turns about a gimbal 14 ft ahead of its exit.

The landing gear is modeled from the scan: the legs, braces, torque links, hoses, wheels, door frames and wells, and the parked stance, 4.45 degrees nose-down. The tire sizes and how far each leg extends in the air are NASA's published figures. The scan shows a dark post under each axle that looks like a museum stand, so the model leaves it out. The legs, braces and doors are linked in `animate.py`: it solves where every joint goes on each frame, extends the legs in flight and lets the runway push them back at touchdown.

The Hubble Space Telescope in the timeline is its 1990 self, built by [`scripts/hubble.py`](./scripts/hubble.py) with its own small textures. The section lengths and widths are NASA's published ones (the servicing mission press kits and media guide), its layout was checked against NASA's own free 3D model, and the colors and small parts follow the photos taken on STS-31. The red NASA logo on its front tube is left out, as on Discovery.

## Where the surface comes from

The skin is the real orbiter's, photographed: the Smithsonian Institution's 3D scan of Discovery at the Udvar-Hazy Center ([Orbiter Space Shuttle OV-103 Discovery](https://sketchfab.com/3d-models/orbiter-space-shuttle-ov-103-discovery-5f7176a2ae284d6b99fc970c9d265c04), CC0 public domain). Our shape and the scan's agree to within a few centimetres, so [`scripts/scan_bake.py`](./scripts/scan_bake.py) lines the scan up nose-to-tail, straightens it along the body's centerline and bakes its color and surface relief onto each part. Where the scan has nothing nearby (inside the payload bay and wheel wells, hidden faces of moving parts), the procedural tile texture from `texture.py` stays. The NASA insignia are painted out; the flag, "United States" and "Discovery" stay, as on the real orbiter.

## Files

| Path | Purpose |
| :--- | :--- |
| [`space_shuttle.blend`](./space_shuttle.blend) | The model, materials and animation |
| [`timeline.json`](./timeline.json) | Phases, visibility schedule, camera views, photos and the web page's text. Read by both Blender and the web page |
| [`scripts/shapes.py`](./scripts/shapes.py) | Single dimensions, from the scan and the HAER drawings |
| [`scripts/measure_nose.py`](./scripts/measure_nose.py) | Measures the nose from the scan into [`scripts/nose_scan.json`](./scripts/nose_scan.json), which `build_model.py` reads. Only needed again if the scan's alignment changes |
| [`scripts/measure_body.py`](./scripts/measure_body.py) | Does the same for the body, wing roots and pods: [`scripts/body_scan.json`](./scripts/body_scan.json) |
| [`scripts/build_model.py`](./scripts/build_model.py) | Builds every object from `shapes.py` and the measured tables, and saves the `.blend` |
| [`scripts/hubble.py`](./scripts/hubble.py) | Builds the Hubble Space Telescope and paints its textures. `build_model.py` calls it; run alone, it replaces only the telescope in the saved `.blend` (run `animate.py` after it) |
| [`scripts/animate.py`](./scripts/animate.py) | Keys the eight phases (rollout, stacking, first launch, return to flight, orbit, Hubble, space station, last landing) |
| [`scripts/check_motion.py`](./scripts/check_motion.py) | Tests that no moving part, the folding landing gear and Hubble's release included, cuts into another and that nothing inside shows through the skin. Run it after changing a shape or a movement |
| [`scripts/texture.py`](./scripts/texture.py) | Bakes the heat-shield textures (tile grids, blanket quilting, elevon and rudder panel lines, tile-to-tile shading, weathering) and the runway asphalt into `textures/` |
| [`scripts/scan_bake.py`](./scripts/scan_bake.py) | Bakes the Smithsonian scan's photo surface onto the parts, over the procedural textures, and paints out the NASA insignia |
| [`scripts/scenery.py`](./scripts/scenery.py) | Builds the Timeline's launch smoke, space station and Earth |
| [`scripts/render.py`](./scripts/render.py) | Renders the phase stills, card and hero image with Cycles |
| [`scripts/export_web.py`](./scripts/export_web.py) | Exports the model and its motion to `web/model.glb` |
| [`photos/`](./photos/) | NASA photos for each phase, with [credits](./photos/CREDITS.md) |
| [`exhibit.md`](./exhibit.md) | The exhibit page: specs, parts for the Inside view, hotspots, facts and story |

Axes: +X is toward the nose, +Y toward the left (port) wing, Z is up. Object names start with what they are (`Cabin_`, `PayloadBay_`, `Doors_`, `Arm_`, `SSME_`, `OMS_`, `Gear_`, ...); props that only appear in the timeline start with `Prop_`, and the runway with `Env_`.

## Rebuild

From `models/space-shuttle/`, in this order. On macOS, `blender` is `/Applications/Blender.app/Contents/MacOS/Blender`. The scripts also run with the `bpy` Python module (`pip install bpy`) in place of `blender -b -P`.

```sh
blender -b --python-exit-code 1 -P scripts/build_model.py
blender -b --python-exit-code 1 -P scripts/animate.py
blender -b --python-exit-code 1 -P scripts/check_motion.py      # about 20 seconds
blender -b --python-exit-code 1 -P scripts/texture.py           # about 3 minutes on 4 CPU cores
blender -b --python-exit-code 1 -P scripts/scan_bake.py         # needs scan/discovery_scan.glb, see below
blender -b --python-exit-code 1 -P scripts/scenery.py
blender -b --python-exit-code 1 -P scripts/render.py            # add -- --scale 50 --samples 16 for a quick look
blender -b --python-exit-code 1 -P scripts/export_web.py
```

`scan_bake.py` needs the scan, which is too large to keep in the repository: download the glTF binary (`.glb`) from the Sketchfab page above and save it as `scan/discovery_scan.glb`. To redo only some parts, name them after `--`, for example `scripts/scan_bake.py -- Wing_Left`; `texture.py` takes part names the same way.

## Interactive web exhibit

The site shows this model at [/models/space-shuttle/](https://blueplanet-ai.github.io/blueprint-museum/models/space-shuttle/), with Explore, Inside and Timeline modes. To preview it, run `npm install` and `npm run dev` from the repository root.
