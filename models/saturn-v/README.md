# Saturn V and Eagle (Apollo 11, 1969)

The rocket that launched Apollo 11 (SA-506) on its launch platform, and the lunar module Eagle (LM-5) as it stood at Tranquility Base, both at full size. The site shows one or the other with a switch. A second copy of Eagle, with its legs folded, rides inside the rocket.

The 380 ft red launch tower is not modeled; only the platform, hold-down arms and tail service masts are.

## Where the shapes come from

- **Rocket:** heights are NASA's vehicle stations from the Saturn V flight manual and drawings; the paint is placed from photos of SA-506.
- **Eagle:** NASA's dimensioned drawing, Apollo 11 photos, and a scan of the lunar module at the Smithsonian used only as a check (none of its geometry is in the model; it is credited in `exhibit.md`).
- **Columbia's cabin:** the Smithsonian's CC0 scan of the real spacecraft, simplified (`scan/columbia_cabin.glb`).
- **Photos:** see `photos/CREDITS.md`.

The model was compared with eight photos by solving for each photo's camera. The four rocket photos line up closely, and so do the photos of Eagle on the Moon and in orbit.

## Rebuild

1. `python scripts/paint.py` paints the rocket's three skin textures.
2. `python scripts/build_model.py` writes `saturn_v.blend`.
3. `python scripts/animate.py` adds the flight and the moving parts. Its keys follow the frame counts in `timeline.json`.
4. `python scripts/export_web.py` writes `web/model.glb`.
5. `python scripts/render.py` renders the timeline stills, and `tools/render-thumbnails.py` the card and page hero.

The scripts run in Python with the `bpy`, `numpy`, `scipy` and `pillow` packages. `rocket.py`, `eagle.py` and `moon.py` build the three subjects, with `shapes.py` and `materials.py` shared between them.
