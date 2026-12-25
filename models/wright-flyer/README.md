# Wright Flyer (1903)

The aircraft that flew at Kitty Hawk on December 17, 1903, at full size, with no pilot, on its launching rail over sand.

## Where the shapes come from

The Smithsonian's CC0 laser scan of the original aircraft. The struts, frame, engine, chain guides and fittings are the scan's own shapes, straightened and simplified. The cloth, ribs, spars, wires, chains, pistons, crankshaft, rail and truck are modeled, fitted to the scan and to photographs from 1903.

Some of what the scan shows is newer than 1903: Orville Wright replaced the crankcase, crankshaft, flywheel and propellers in 1916.

## Rebuild

1. Download the scan (313 MB, link at the top of `scripts/straighten.py`) and unzip it outside the repository.
2. `python scripts/straighten.py <scan folder> <work folder>` levels it and takes the warp out of the wings.
3. `python scripts/lighten.py <work folder>` simplifies each piece.
4. `python scripts/build_model.py <work folder>` writes `wright_flyer.blend`.
5. `python scripts/animate.py` adds the moving parts.
6. `python scripts/export_web.py` writes `web/model.glb`.

Steps 1 to 3 are needed only to change the shapes. The scripts run in Python with the `bpy`, `numpy` and `scipy` packages.
