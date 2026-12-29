# Blueprint Museum

A growing digital museum of famous structures and machines, built in Blender and explorable in the browser. Every exhibit lets you turn the model, look inside it with an X-ray or a sliding cross-section, and read the story behind it.

**Visit:** https://blueplanet-ai.github.io/blueprint-museum/

## Models

<!-- models:start (written by `npm run readme`, do not edit by hand) -->
| Model | Status | Folder |
| :--- | :--- | :--- |
| [Golden Gate Bridge](https://blueplanet-ai.github.io/blueprint-museum/models/golden-gate-bridge/) | Open: Explore, Inside, Timeline | [`models/golden-gate-bridge`](./models/golden-gate-bridge/) |
| [Space Shuttle Discovery](https://blueplanet-ai.github.io/blueprint-museum/models/space-shuttle/) | Open: Explore, Inside, Timeline | [`models/space-shuttle`](./models/space-shuttle/) |
| [McLaren MP4/4](https://blueplanet-ai.github.io/blueprint-museum/models/mclaren-mp4-4/) | Open: Explore, Inside, History | [`models/mclaren-mp4-4`](./models/mclaren-mp4-4/) |
| [Wright Flyer](https://blueplanet-ai.github.io/blueprint-museum/models/wright-flyer/) | Open: Explore, Inside, History | [`models/wright-flyer`](./models/wright-flyer/) |
| [Saturn V and Eagle](https://blueplanet-ai.github.io/blueprint-museum/models/saturn-v/) | Open: Explore, Inside, Timeline | [`models/saturn-v`](./models/saturn-v/) |
| [Big Ben's Clock](https://blueplanet-ai.github.io/blueprint-museum/models/big-ben/) | Open: Explore, Inside, Timeline, History | [`models/big-ben`](./models/big-ben/) |
| Hoover Dam, Statue of Liberty, Curiosity Mars Rover, Colosseum, Eiffel Tower, Empire State Building, Boeing 747, Great Pyramid of Giza, Ford Model T, Union Pacific Big Boy, Artemis SLS and Orion, Pantheon | Planned | [`models/`](./models/) |
<!-- models:end -->

## Working on the site

Needs Node.js 22 (22.23 or later). It does not need Blender: the exported models and renders are in the repository, and Blender is only for changing a model.

```sh
npm install
npm run dev        # preview at http://localhost:4321/blueprint-museum/
npm run build      # build the site into dist/
npm run check      # look for type errors in the pages and the viewer
npm run readme     # update the Models table above from models/
```

- `models/<slug>/exhibit.md`: each exhibit's content. See [adding a model](./docs/adding-a-model.md).
- `src/site.config.ts`: the museum's name, description and categories.
- `src/scripts/viewer/`: the 3D viewer (Three.js) with its Explore, Inside, Timeline and History modes.
- `tools/prepare-assets.mjs`: copies renders and compresses models into `public/models/` before each build.

The site deploys to GitHub Pages from `main` through [GitHub Actions](./.github/workflows/deploy.yml). Each pull request gets a test build, `npm run check`, and a check that the Models table is up to date (`npm run readme -- --check`).

### Model files and repository size

`models/<slug>/web/*.glb` holds each model as Blender exports it. Before every build, `tools/prepare-assets.mjs` compresses these into `public/models/` (not committed), adds a copy with smaller textures for phones when a model needs one, and warns about any compressed file over 25 MB. More in [adding a model](./docs/adding-a-model.md#file-sizes).

Git keeps every version of every `.blend` and `.glb` file, so each new export adds its full size to the repository for good (about 430 MB in December 2026). To keep that in check:

- Commit a model's `.blend` and `.glb` when a change is finished, not after every trial export.
- Keep downloaded scans and other large source files out of the repository, and note in the model's README where to get them.
- Keep each file under 50 MB. GitHub warns above that and refuses files over 100 MB.

## License

© 2026 Chuhee Lee.

- **Code** (the site, viewer and tools): [MIT](./LICENSE).
- **Models, renders and writing** (`.blend` and `.glb` files, renders, timelines and exhibit text): [CC BY-NC 4.0](./LICENSE-CONTENT). Share and adapt them for non-commercial use with credit to "Chuhee Lee, Blueprint Museum".
- **Photos** in `models/*/photos/`: public domain or Creative Commons, with the photographer and license in each folder's `CREDITS.md`.
- **Attribution and exceptions:**
  - The MP4/4 track maps (`map_*.png` in [`models/mclaren-mp4-4/drawings/`](./models/mclaren-mp4-4/drawings/CREDITS.md)) are adapted from Wikimedia Commons and are CC BY-SA 4.0.
  - [Discovery](./models/space-shuttle/README.md), the [Wright Flyer](./models/wright-flyer/README.md) and [Columbia in the Saturn V](./models/saturn-v/README.md) are built from the Smithsonian's 3D scans. The original scans are CC0, free for anyone to use.
  - The lettering font in [`models/big-ben/fonts/`](./models/big-ben/fonts/), UnifrakturCook, is under the [SIL Open Font License](./models/big-ben/fonts/OFL-UnifrakturCook.txt).
