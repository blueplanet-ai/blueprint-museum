# Golden Gate Bridge — Animated Construction Sequence (Blender)

A 1:10 scale (`1 BU = 10 m`, Z-up) Blender replica of the Golden Gate Bridge set in a golden-hour San Francisco Bay environment, built for educational construction-history video production.

![Golden Gate Bridge Opening Day](./renders/hero_opening_day.jpg)

## Scene Organization

- `01_Environment` — San Francisco Bay water, Marin Headlands, Presidio Bluffs, and historic Fort Point
- `02_Piers_And_Anchorages` — North & South piers, elliptical fender, concrete pylons, and anchorage housings
- `03_Towers` — Both Art Deco towers split into 6 chronological tiers (`01_Lower_Bracing` through `06_Aviation_Beacons`)
- `04_Cables_And_Suspenders` — Main suspension cables, cable bands, and vertical suspender ropes
- `05_Deck_And_Truss` — Stiffening truss, roadway asphalt, sidewalks, center median, lane markings, Art Deco railings, and lampposts
- `06_Approaches` — South Fort Point steel arch, viaduct piers, and North Marin approach girders
- `07_Lighting_And_Cameras` — Golden-hour sun & sky fill, 4 static cameras, and `Cam_Timeline_Animated` tracking `Cam_Target_Animated`
- `08_Construction_Props` — Chronological sub-collections for the South access trestle, 3 derrick barges, climbing creeper cranes, temporary catwalks, aerial spinning wheels, 4 deck traveler cranes, suspended safety net, and painting gantries

## Keyframed Timeline (Frames 1–720 @ 30 fps)

| Frames | Timeline Marker | Construction Milestone |
| :--- | :--- | :--- |
| **1–90** | `P1_1933_Trestle_Piers` | North Pier, South Access Trestle, and bobbing Derrick Barges |
| **91–180** | `P2_1934_Fender_Anchorages` | Elliptical Fender, South Pier, Concrete Pylons, and Anchorages |
| **181–320** | `P3_1935_Towers_Rise` | Tier-by-tier tower erection with climbing Creeper Cranes |
| **321–430** | `P4_1935-36_Cable_Spinning` | Temporary Catwalks, shuttling Spinning Wheels, and Main Cables |
| **431–540** | `P5_1936_Truss_SafetyNet` | Suspenders, Stiffening Truss, Safety Net, and 4 advancing Deck Traveler Cranes |
| **541–620** | `P6_1937_Arch_Paving_Paint` | Fort Point Arch, Approaches, Paving, Railings, Lampposts, Beacons, and Paint Gantries |
| **621–720** | `P7_May1937_OpeningDay` | Paint Gantries hidden for the completed Golden-Hour Opening Day finale |

### Construction Previews

| Phase 3: Towers Rising & Creeper Cranes | Phase 5: Stiffening Truss & Safety Net |
| :---: | :---: |
| ![Phase 3 Towers](./renders/phase3_towers_creeper_cranes.jpg) | ![Phase 5 Truss](./renders/phase5_truss_safety_net.jpg) |

## Files

| Path | Purpose |
| :--- | :--- |
| [`golden_gate_bridge.blend`](./golden_gate_bridge.blend) | The model, materials, lights, and animation |
| [`timeline.json`](./timeline.json) | Phases, pacing, visibility schedule, camera moves, and the web page's text. Read by both Blender and the web page |
| [`scripts/upgrade_realism.py`](./scripts/upgrade_realism.py) | Paints the textures, unwraps the UVs, sets up the painted-steel, concrete and asphalt materials, carves and bakes the terrain, and adds the render-only haze. Already applied to the `.blend`; it does nothing if run again |
| [`scripts/fix_road.py`](./scripts/fix_road.py) | Keeps the hills below the road and the truss beams under the deck. Already applied to the `.blend`; it does nothing if run again |
| [`textures/`](./textures/) | Tileable paint, concrete and asphalt textures (colour, roughness, normal) and the baked terrain, all made by `upgrade_realism.py` |
| [`scripts/setup_animation.py`](./scripts/setup_animation.py) | Rebuilds the animation in the `.blend` from `timeline.json`. Safe to rerun |
| [`scripts/render.py`](./scripts/render.py) | Renders one still per phase, or the full video |
| [`scripts/export_web.py`](./scripts/export_web.py) | Exports the model and machinery motion to `web/bridge.glb` |
| [`exhibit.md`](./exhibit.md) | The exhibit page: specs, parts for the Inside view, hotspots, facts and story |

Axes: +X is north (Marin), +Y is west (the ocean side), Z is up. `Render_Haze` is a thin volume of golden haze used only in renders; it is not exported to the web.

## Materials

The steel is painted, so it is not metallic: International Orange with plate seams, rivet rows, grime under each splice and rust-brown runs, and roughness that changes across the surface. The piers, pylons and anchorages are board-formed concrete with lift lines and water stains, and the roadway is asphalt. The textures are tileable and projected at a fixed world size (16 m per repeat for the paint), so seams on the towers run level and are the same size everywhere. The hills are baked from a procedural land cover: late-spring grass, coastal scrub and cypress, red chert cliffs on the Marin side and grey serpentine on the Presidio side.

## Usage

### Preview in Blender
Open `golden_gate_bridge.blend` in Blender 5.2+ and press **Spacebar** in Camera View (`Cam_Timeline_Animated`) to play the 24-second sequence. Timeline markers jump to each milestone.

### Change the pacing, schedule, or camera
Edit `timeline.json`:

- `phases[].frames` sets how long a phase lasts. Everything in that phase stretches to match and later phases shift along, which makes it easy to fit narration.
- `visibility`, `camera.keys[].frame`, `phases[].start`, and `phases[].still` use the original 1–720 frame numbers. Leave them alone when you change `frames`.
- `fps` changes playback speed only.

Then rebuild from `models/golden-gate-bridge/`, in this order. On macOS, `blender` is `/Applications/Blender.app/Contents/MacOS/Blender`.

```sh
blender -b golden_gate_bridge.blend --python-exit-code 1 -P scripts/setup_animation.py -- --save
blender -b golden_gate_bridge.blend --python-exit-code 1 -P scripts/render.py            # Cycles; add -- --scale 50 --samples 16 for a quick look
blender -b golden_gate_bridge.blend --python-exit-code 1 -P scripts/export_web.py
```

You can also run `setup_animation.py` from Blender's **Scripting** workspace and save the file yourself.

### Render the video
```sh
blender -b golden_gate_bridge.blend --python-exit-code 1 -P scripts/render.py -- --video
```
This writes `renders/construction_sequence.mp4` (not tracked by git). Add `--scale 25` for a quick preview.

### Interactive web exhibit
The site shows this model at [/models/golden-gate-bridge/](https://blueplanet-ai.github.io/blueprint-museum/models/golden-gate-bridge/), with Explore, Inside and Timeline modes. To preview it, run `npm install` and `npm run dev` from the repository root. The Timeline mode reads `timeline.json`, so changes there show up without re-exporting.
