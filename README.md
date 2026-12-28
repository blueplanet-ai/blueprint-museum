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

Needs Node.js 22.

```sh
npm install
npm run dev        # preview at http://localhost:4321/blueprint-museum/
npm run build      # build the site into dist/
npm run readme     # update the Models table above from models/
```

- `models/<slug>/exhibit.md`: each exhibit's content. See [adding a model](./docs/adding-a-model.md).
- `src/site.config.ts`: the museum's name, description and categories.
- `src/scripts/viewer/`: the 3D viewer (Three.js) with its Explore, Inside, Timeline and History modes.
- `tools/prepare-assets.mjs`: copies renders and compresses models into `public/models/` before each build.

The site deploys to GitHub Pages from `main` through [GitHub Actions](./.github/workflows/deploy.yml).

## License

© 2026 Chuhee Lee.

- **Code** (the site, viewer and tools): [MIT](./LICENSE).
- **Models, renders and writing** (`.blend` and `.glb` files, renders, timelines and exhibit text): [CC BY-NC 4.0](./LICENSE-CONTENT). Share and adapt them for non-commercial use with credit to "Chuhee Lee, Blueprint Museum".
- **Photos** in `models/*/photos/`: public domain or Creative Commons, with the photographer and license in each folder's `CREDITS.md`. The MP4/4 track maps are CC BY-SA 4.0.
