# Saturn V and Eagle (Apollo 11, 1969)

The rocket that launched Apollo 11 (SA-506) on its launch platform, and the lunar module Eagle (LM-5) as it stood at Tranquility Base, both at full size. The site shows one or the other with a switch. A second copy of Eagle, with its legs folded, rides inside the rocket.

The 380 ft red launch tower is not modeled; only the platform, hold-down arms and tail service masts are. The Timeline's liftoff step adds Launch Pad 39A under them (`scripts/pad.py`): the concrete pad, its flame trench and deflector, the land around it, fire and smoke.

## Where the shapes come from

- **Rocket:** heights are NASA's vehicle stations from the Saturn V flight manual and drawings; the paint is placed from photos of SA-506.
- **Eagle:** NASA's dimensioned drawing, Apollo 11 photos, and a scan of the lunar module at the Smithsonian used only as a check (none of its geometry is in the model; it is credited in `exhibit.md`).
- **Columbia's cabin:** the Smithsonian's CC0 scan of the real spacecraft, simplified (`scan/columbia_cabin.glb`).
- **Columbia after reentry:** the outside of the same scan, fitted to our cone by `scorched.py` (`scan/columbia_scorched.glb`). It shows the spacecraft as it is in the museum today. The hatch and its window are ours, because the museum shows the hatch separately.
- **Earth and Moon in the timeline:** NASA's Blue Marble Next Generation map of the Earth (`textures/earth_nasa.jpg`) and its Lunar Reconnaissance Orbiter color map of the Moon (`textures/moon_nasa.jpg`), both public domain. The clouds and the smallest craters are painted on by `space.py`. Both globes are far smaller and closer than they should be, so they fit the scene.
- **Photos:** see `photos/CREDITS.md`.

The model was compared with eight photos by solving for each photo's camera. The four rocket photos line up closely, and so do the photos of Eagle on the Moon and in orbit.

## Rebuild

1. `python scripts/paint.py` paints the rocket's three skin textures.
2. `python scripts/build_model.py` writes `saturn_v.blend`.
3. `python scripts/animate.py` adds the flight and the moving parts. Its keys follow the frame counts in `timeline.json`.
4. `python scripts/export_web.py` writes `web/model.glb`.
5. `python scripts/render.py` renders the timeline stills (the liftoff's is a picture of the site's own 3D view, where the smoke is soft), and `tools/render-thumbnails.py` the card and page hero.

The scripts run in Python with the `bpy`, `numpy`, `scipy` and `pillow` packages. `rocket.py`, `eagle.py` and `moon.py` build the three subjects and `space.py` what the timeline adds around them, with `shapes.py` and `materials.py` shared between them.
