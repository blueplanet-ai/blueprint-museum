---
# Copy this folder with `npm run new-model -- <slug> "<Title>"`, then fill this in.
# The folder name is the page URL: models/<slug>/ becomes /models/<slug>/.
title: New model
category: landmarks # landmarks, aircraft, spacecraft, vehicles, robots or scifi (see src/site.config.ts)
status: planned # planned -> workshop -> published (only published models get a page)
# added: 2026-01-31 # the day it is published; needed once published. The newest exhibit comes first on the home page
order: 99 # build order among planned and workshop models: 1 is next
year: "1900"
sortYear: 1900 # for the Through time line; negative for BC
place: City, Country
summary: One or two sentences for the home page card and link previews.

# Files. Images live in renders/, the web model in web/ (written by scripts/export_web.py).
card: card.jpg # 4:3 golden-hour render for the home page (tools/render-thumbnails.py)
hero: hero.jpg # wide render for the page header and link previews
model: model.glb
timeline: false # true to add a Timeline mode from timeline.json (see the Golden Gate Bridge)
scale: "1:10"
environment: studio # starting look: studio, bay (sky and water) or showroom (cars); Blue sky and Golden hour are offered for all
# view: { position: [30, 12, 40], target: [0, 5, 0] } # starting camera; default: fit the whole model
hide: [] # object-name prefixes hidden in Explore and Inside, e.g. [Prop_]
insideHide: [] # also hidden in Inside, e.g. scenery: [Env_]
# Inside > Section: a cross-section you slide along the model. All optional.
# section:
#   axis: x          # default: the model's longer horizontal axis
#   start: 0.4       # where the slider starts, 0 to 1
#   camera:          # camera and target, as offsets from the cut point on the axis
#     position: [7, 8, 4.6]
#     target: [-2, 6.2, 0]

specs:
  - { label: Height, value: "100 m" }

# The Inside mode's parts list. `match` lists the Blender object-name prefixes in each part.
# A part can add an inset close-up drawn in code, e.g. a cable's cut end:
#   closeup: { kind: strands, strands: 61, wires: 452, caption: "..." }
parts:
  - name: Outer shell
    note: What this part does, in one sentence.
    match: [Shell_]
  - name: Engine
    note: What this part does, in one sentence.
    match: [System_Engine_]
    # view: { position: [8, 4, 10], target: [2, 1, 0] } # X-ray camera; default: frame the whole part
    # glass: [System_Engine_Case] # shown as glass, so what is inside can be seen

# Numbered points of interest in Explore mode, each tied to one Blender object.
hotspots:
  - label: Engine
    object: System_Engine_Main
    text: One or two sentences about this feature.
    # view: { position: [8, 4, 10], target: [2, 1, 0] } # when the default camera ends up behind something
    # moves: { Cover: "Off" } # moving parts to set while this point is selected

facts:
  - A short, surprising fact.

sources:
  - title: Where the facts came from
    url: https://example.org/
---

## History

Write the story in your own words.

## How it works

Explain the parts, and point readers to the **Inside** view.
