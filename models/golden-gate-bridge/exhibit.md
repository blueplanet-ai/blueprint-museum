---
title: Golden Gate Bridge
category: landmarks
status: published
added: 2026-12-13
year: "1933–1937"
sortYear: 1937
place: San Francisco, California
summary: Rotate the bridge, see how its cables and towers carry the load, and watch four years of construction unfold in seven phases.
card: card.jpg
hero: hero_opening_day.jpg
model: bridge.glb
timeline: true
scale: "1:10 (1 Blender unit = 10 m)"
environment: bay
view:
  position: [-112, 26, 76]
  target: [0, 9.5, 0]
hide: [Prop_]
insideHide: [Env_]
ground: [Env_] # and the bay's water
terrain: [Env_Marin, Env_Presidio]
section:
  axis: x
  start: 0.41
  camera:
    position: [7, 8, 4.6]
    target: [-2, 6.2, 0]
specs:
  - { label: Main span, value: "4,200 ft" }
  - { label: Total length, value: "8,981 ft" }
  - { label: Tower height above water, value: "746 ft" }
  - { label: Clearance above high water, value: "220 ft" }
  - { label: Opened, value: "May 27, 1937" }
  - { label: Chief engineer, value: Joseph Strauss }
parts:
  - name: Main cables
    note: Two cables, each 36⅜ in thick and made of 27,572 wires, carry the deck's weight to the towers and anchorages.
    match: [Cable_Main, Cable_Bands]
    view: { position: [-30, 27, 27], target: [-55, 17, 0] }
    closeup:
      kind: strands
      strands: 61
      wires: 452
      caption: "Cut end of a main cable: 61 strands of about 452 wires each, squeezed into one round cable (wires simplified)."
  - name: Towers
    note: Two 746 ft steel towers, built from riveted cells and stepping in at each tier.
    match: [Tower_]
    view: { position: [-38, 22, 30], target: [-64, 11.5, 0] }
  - name: Suspender ropes
    note: Vertical ropes hang from the main cables and hold up the deck.
    match: [Suspenders_]
    view: { position: [4, 14, 17], target: [-14, 9.5, 0] }
  - name: Deck and stiffening truss
    note: The steel truss under the roadway stiffens the deck against wind and traffic.
    match: [Deck_]
    view: { position: [10, 10.5, 12], target: [-4, 6.4, 0] }
  - name: Anchorages and pylons
    note: Massive concrete blocks at each end hold the cable ends to the ground.
    match: [Anchorage_, Pylon_]
    view: { position: [-84, 14, 22], target: [-101, 4, 0] }
  - name: Piers and fender
    note: The south tower stands on a pier built in open water inside a concrete fender.
    match: [Pier_]
    view: { position: [-50, 8, 14], target: [-64, 0.6, 0] }
  - name: Approaches
    note: The Fort Point arch and approach viaducts carry the road to land at each end.
    match: [Approach_]
    view: { position: [-104, 9, 27], target: [-122, 3.5, 0] }
hotspots:
  - label: South tower
    object: Tower_South_05_Tier4_Crown
    text: The towers rise 746 ft above the water. Workers rode creeper cranes up the tower as each tier was added.
  - label: Main cables
    object: Cable_Main_West
    marker: [-59.5, 21.1, -1.62]
    view: { position: [-49, 25, -10], target: [-61.5, 21, -1] }
    text: Each main cable holds 27,572 wires. Laid end to end, the wire in both cables would run 80,000 miles.
  - label: South pier and fender
    object: Pier_South_Elliptical_Fender
    text: The south pier was built in the open ocean, 1,100 ft from shore, inside a concrete fender that held back the tides.
  - label: Fort Point arch
    object: Approach_South_FortPoint_Arch
    view: { position: [-101, 6.5, 24], target: [-119, 3.2, 0] }
    text: Rather than demolish Civil War-era Fort Point, engineers carried the road over it on a steel arch.
facts:
  - The wire in the two main cables would circle the Earth more than three times.
  - A safety net under the deck caught 19 workers during construction. They called themselves the Halfway to Hell Club.
  - The color, International Orange, began as the primer on the steel. Architect Irving Morrow kept it because it stands out in fog and suits the hills.
  - When it opened, the 4,200 ft main span was the longest suspension span in the world. It held the record until 1964.
  - About 200,000 people walked across on opening day, May 27, 1937, before it opened to cars the next day.
sources:
  - title: "Golden Gate Bridge Highway & Transportation District: design and construction statistics"
    url: https://www.goldengate.org/bridge/history-research/statistics-data/design-construction-stats/
  - title: "Golden Gate Bridge exhibits: spinning the main cables"
    url: https://goldengate.org/exhibits/spinning-the-main-cables
  - title: "PBS American Experience: Golden Gate Bridge"
    url: https://www.pbs.org/wgbh/americanexperience/features/goldengate-spinning
---

## History

For decades, engineers said the Golden Gate could not be bridged. The strait is a mile wide, swept by tides, fog and winds over 60 mph, and the water is more than 300 ft deep in places. Engineer Joseph Strauss spent more than ten years winning support for a bridge, and voters approved the bonds to pay for it in 1930, at the start of the Great Depression.

Construction began on January 5, 1933. It took four years to sink the piers, raise the towers, spin the cables and hang the deck. The bridge opened to people on foot on May 27, 1937, and to cars the next day.

Strauss got the credit, but much of the engineering was done by others. Charles Ellis worked out the structural calculations, Leon Moisseiff contributed the theory that let the deck be so slender, and architect Irving Morrow designed the Art Deco towers, the lighting and the famous color.

## How it works

A suspension bridge hangs its deck from cables instead of holding it up from below. The weight of the deck and traffic pulls down on the **suspender ropes**, which pull on the two **main cables**. The cables drape over the tops of the **towers**, which push that load straight down into the **piers**, and their ends are tied into the **anchorages**, huge concrete blocks on land.

The **stiffening truss** under the roadway spreads loads along the deck and keeps it from twisting in the wind. Switch to **Inside** above and pick a part to see where each piece sits.

## Building it

The **Timeline** mode follows the seven construction phases, from the access trestle and piers in 1933 to opening day in 1937. The cranes, barges and cable-spinning wheels move as they did on site. Each phase also shows a photo or film frame from the time, most taken by Army and Navy aviators, so you can compare the model with the real site. Click a picture to see it larger.
