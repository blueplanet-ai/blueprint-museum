---
title: Wright Flyer
category: aircraft
status: published
added: 2026-12-24
year: "1903"
sortYear: 1903
place: Kitty Hawk, North Carolina
summary: Warp the wings, run the homemade engine and take the fabric off the first powered airplane to fly, built from the Smithsonian's laser scan of the real one.
card: card.jpg
hero: hero.jpg
model: model.glb
timeline: false
scale: "1:1 (1 unit = 1 m)"
environment: studio
view:
  position: [9.1, 2.8, 9.0]
  target: [-0.4, 1.1, 1.1]
hide: []
insideHide: [Env_]
ground: [Env_, Launch_]
groundColor: "#ab9871"
tags:
  - { label: Front, object: Elevator_Upper_Fabric, at: [1.95, 1.2, 0], main: true }
  - { label: Back, object: Rudder_Left_Fabric, at: [-4, 2.05, 0] }
moving:
  - { name: Wing warping, states: [Roll left, Level, Roll right], rest: 1, objects: [Wing_, Wires_, Slide_Cradle, Hinge_Rudder], frames: [10, 25, 40] }
  - { name: Elevator, states: [Down, Level, Up], rest: 1, objects: [Hinge_Elevator_, Elevator_Struts_, Elevator_Fittings_], frames: [50, 62, 74] }
  - { name: Engine, states: [Stopped, Running], objects: [Spin_, Slide_Piston_, Swing_Rod_, Drive_Chain_, Engine_Timing_Chain], frames: [100, 220], loop: true }
  - { name: Fabric, states: ["On", "Off"], objects: [Wing_Fabric_, Elevator_Upper_Fabric, Elevator_Lower_Fabric, Rudder_Left_Fabric, Rudder_Right_Fabric], frames: [1, 2], conceal: true }
  - { name: Engine cover, states: ["On", "Off"], objects: [Engine_Case], frames: [1, 2], conceal: true }
  - { name: Takeoff, states: [On the rail, In the air], objects: [Flyer, Slide_Truck], frames: [240, 330], view: { position: [18.5, 2.6, 13], target: [5.5, 2.4, 0.3] } }
section:
  axis: z
  start: 0.53
  camera: { position: [2.6, 2.1, 4.6], target: [-0.2, 1.1, 0] }
specs:
  - { label: Wingspan, value: "40 ft 4 in (12.3 m)" }
  - { label: Length, value: "21 ft 1 in (6.4 m)" }
  - { label: Wing area, value: "510 sq ft (47 m²)" }
  - { label: Weight, value: "605 lb (274 kg) without the pilot" }
  - { label: Engine, value: "4 cylinders, about 12 hp" }
  - { label: Propellers, value: "two, 8.5 ft (2.6 m), about 350 rpm" }
  - { label: First flight, value: "120 ft (37 m) in 12 seconds" }
  - { label: Longest flight, value: "852 ft (260 m) in 59 seconds" }
parts:
  - name: Wings
    note: Two spruce spars and ash ribs about a foot apart, covered in plain cotton muslin. The right wing is four inches longer, to balance the engine sitting on that side.
    match: [Wing_Fabric_, Wing_Ribs_, Wing_Spars_, Wing_Edge_]
    glass: [Wing_Fabric_]
  - name: Struts and wires
    note: Nine pairs of spruce struts hold the wings apart. The hooks at their ends let the outer wings twist.
    match: [Wing_Strut, Wires_]
  - name: Elevator
    note: Two small wings out in front. Tilting them points the nose up or down.
    match: [Elevator_]
    glass: [Elevator_Upper_Fabric, Elevator_Lower_Fabric]
  - name: Rudder
    note: Two upright surfaces at the back that turn together. They work with the wing warping, not on their own.
    match: [Rudder_]
    glass: [Rudder_Left_Fabric, Rudder_Right_Fabric]
  - name: Frame and skids
    note: The Flyer had no wheels. It landed on two long wooden runners.
    match: [Frame_]
  - name: Engine
    note: Four cylinders lying on their sides in an aluminum case. Its glass cover here shows the crankshaft, rods and pistons.
    match: [Engine_]
    glass: [Engine_Case]
    view: { position: [-0.55, 1.95, 1.75], target: [-1.02, 0.85, 0.4] }
  - name: Chains and propeller shafts
    note: Bicycle-style chains run through steel tubes from the engine to the propellers. The left one is crossed, so that propeller turns the other way.
    match: [Drive_]
  - name: Propellers
    note: Carved from two layers of spruce glued together and shaped like twisted wings, an idea the brothers worked out themselves.
    match: [Propeller_]
  - name: Pilot's controls
    note: A cradle for the pilot's hips, a lever for the left hand and a bar for the feet. There was no seat.
    match: [Controls_]
    view: { position: [0.7, 2.2, -1.9], target: [-0.9, 0.65, -0.45] }
  - name: Cooling and fuel
    note: Water from the tall, narrow tank cools the engine. The small tank on a front strut feeds it gasoline by gravity.
    match: [Cooling_, Fuel_]
  - name: Instruments
    note: A wind meter for the distance flown through the air, and a stopwatch. A third instrument counted the engine's turns. It is not in the model.
    match: [Instruments_]
    view: { position: [0.65, 1.15, 0.35], target: [-0.45, 0.93, -0.03] }
  - name: Launching rail and truck
    note: The Flyer sat on a plank with two small rollers and ran along a wooden rail until it lifted off.
    match: [Launch_]
    view: { position: [2.6, 1.1, 3.4], target: [-0.7, 0.1, 0] }
hotspots:
  - label: Which way is forward?
    object: Elevator_Upper_Fabric
    marker: [1.95, 0.62, 1.55]
    view: { position: [7.5, 7.5, 8.5], target: [-0.6, 0.6, 0.3] }
    moves: { Takeoff: On the rail }
    arrow: { from: [2.3, 0.03, 1.75], to: [5.2, 0.03, 1.75] }
    figure: { file: drawings/forward.svg, alt: "Two planes seen from above, both flying the same way. The Wright Flyer has its small wings in front. Most planes now have them at the back." }
    text: The small pair of wings goes first. The Flyer looks backward to us because most planes since then carry their small wings at the tail.
  - label: Hip cradle
    object: Controls_Cradle_Pad
    view: { position: [0.55, 1.75, -1.75], target: [-0.87, 0.72, -0.5] }
    moves: { Takeoff: On the rail }
    text: The pilot lay on the wing with his hips in this padded cradle. Sliding it sideways pulled wires that twisted the wings and turned the rudder.
  - label: Wing warping
    object: Wing_Fabric_Upper
    marker: [-1.5, 2.22, -5.4]
    view: { position: [-9.0, 2.6, -6.4], target: [-1.2, 1.3, -1.2] }
    moves: { Wing warping: Roll left, Takeoff: On the rail }
    text: The whole outer wing twists. One side meets the air at a steeper angle and lifts more, so the Flyer rolls. This was the brothers' key idea, and airplanes still roll this way. Most now use hinged flaps called ailerons.
  - label: Elevator lever
    object: Controls_Elevator_Lever
    view: { position: [1.15, 1.35, -1.75], target: [-0.1, 0.75, -0.55] }
    moves: { Takeoff: On the rail }
    text: Worked with the left hand. A wire from its drum tilted the elevator in front.
  - label: Front elevator
    object: Elevator_Upper_Fabric
    view: { position: [5.0, 1.9, -3.0], target: [1.5, 1.05, 0] }
    moves: { Takeoff: On the rail }
    text: It sat in front so that a stalled Flyer would settle flat and not dive. It was also very touchy, and the first flights went up and down like a rollercoaster. Most airplanes today carry it in the tail.
  - label: Engine
    object: Engine_Case
    view: { position: [-0.35, 1.9, 1.95], target: [-1.0, 0.85, 0.42] }
    moves: { Engine cover: "Off", Engine: Running, Takeoff: On the rail }
    text: Built in six weeks by Charlie Taylor, the brothers' mechanic. The cover is off here to show four pistons sliding sideways. The case, crankshaft and flywheel on the real aircraft are replacements fitted in 1916.
  - label: Water tank
    object: Cooling_Radiator
    marker: [-0.44, 1.75, 0]
    view: { position: [2.2, 2.0, 1.9], target: [-0.5, 1.35, 0.1] }
    moves: { Takeoff: On the rail }
    text: Water from this tall tank ran through hoses and around the cylinders to carry off their heat. It looks big for a small engine, but it only had to last for a short flight.
  - label: Gas tank
    object: Fuel_Tank
    view: { position: [0.9, 1.95, -2.4], target: [-0.45, 1.95, -0.95] }
    moves: { Takeoff: On the rail }
    text: It holds about a quart and a half of gasoline. There is no fuel pump. The tank hangs high on a strut, so the fuel runs down to the engine by itself.
  - label: Crossed chain
    object: Drive_Chain_Left
    marker: [-1.33, 1.05, -0.12]
    view: { position: [-3.1, 1.75, -0.55], target: [-1.3, 1.1, -0.35] }
    moves: { Engine: Running, Takeoff: On the rail }
    text: This chain crosses over itself inside its tubes, so the left propeller turns the opposite way to the right one. Their twisting forces cancel out.
  - label: Propeller
    object: Propeller_Right
    view: { position: [-5.4, 2.0, 3.4], target: [-2.4, 1.5, 1.5] }
    moves: { Takeoff: On the rail }
    text: The brothers treated a propeller as a wing that turns, and tested shapes in their own wind tunnel. The blades push from behind the wings.
  - label: Twin rudder
    object: Rudder_Left_Fabric
    view: { position: [-7.0, 2.1, -2.7], target: [-3.9, 1.2, 0] }
    moves: { Wing warping: Roll left, Takeoff: On the rail }
    text: Linked to the cradle, so it always turned as the wings warped. It stopped the nose from swinging the wrong way in a turn, which had sent their 1902 glider into spins.
  - label: Wind meter and stopwatch
    object: Instruments_Anemometer
    view: { position: [0.62, 1.1, 0.3], target: [-0.44, 0.93, -0.04] }
    moves: { Takeoff: On the rail }
    text: The little fan measured how far the Flyer moved through the air, and the stopwatch timed it. One lever stopped them both and cut the fuel.
  - label: Launching rail
    object: Launch_Truck
    view: { position: [1.7, 0.55, 2.6], target: [-0.7, 0.12, 0] }
    moves: { Takeoff: On the rail }
    text: A 60-foot track of two-by-fours topped with a metal strip. The skids sat on a plank with two small rollers, which stayed behind when the Flyer lifted off.
facts:
  - All four flights on December 17, 1903, add up to less than two minutes in the air.
  - The first flight covered 120 feet, less than the length of many jet airliners.
  - The brothers tossed a coin to choose the first pilot. Wilbur won, but his try on December 14 ended in the sand after about 3.5 seconds.
  - Pieces of the Flyer's wood and fabric went to the Moon with Neil Armstrong in 1969.
  - A scrap of its fabric is on Mars, under the solar panel of the Ingenuity helicopter.
  - From 1928 to 1948 the Flyer was in England, not in the United States.
sources:
  - title: "Smithsonian: 1903 Wright Flyer (object page and CC0 3D scan)"
    url: https://www.si.edu/object/1903-wright-flyer:nasm_A19610048000
  - title: "National Park Service: The first flight"
    url: https://www.nps.gov/wrbr/learn/historyculture/thefirstflight.htm
  - title: "National Park Service: The Wright Flyer"
    url: https://www.nps.gov/articles/wrightflyer.htm
  - title: "Air & Space Magazine: The original"
    url: https://www.smithsonianmag.com/air-space-magazine/the-original-3804427/
  - title: "Smithsonian: The Wright Brothers' Engines and Their Design"
    url: https://gutenberg.org/files/38739/38739-h/38739-h.htm
  - title: "PBS NOVA: Pilot the 1903 Flyer"
    url: https://www.pbs.org/wgbh/nova/wright/flye-nf.html
  - title: "Smithsonian: Wright 1903 propeller"
    url: https://www.si.edu/object/wright-brothers-propeller-fixed-pitch-1903-wright-flyer:nasm_A19830381000
  - title: "Google Arts & Culture: 1903 Wright Flyer fuel tank"
    url: https://artsandculture.google.com/asset/1903-wright-flyer-fuel-tank/sgF9N4rPkE4UBw
  - title: "Wikipedia: Wright Flyer"
    url: https://en.wikipedia.org/wiki/Wright_Flyer
---

## History

Wilbur and Orville Wright ran a bicycle shop in Dayton, Ohio. From 1900 they spent their free months on the windy sand hills near Kitty Hawk, North Carolina, learning to fly gliders. Others were building stronger engines. The brothers worked on a harder problem: how to steer.

By the end of 1902 their glider could be controlled in every direction. In 1903 they built a larger machine, with an engine made by their mechanic, Charlie Taylor, and two propellers of their own design. On December 17, 1903, in a cold wind, Orville flew it for 12 seconds. The brothers took turns, and around noon Wilbur stayed up for 59 seconds.

Minutes after that landing, a gust of wind rolled the Flyer over and wrecked it. It never flew again. The repaired aircraft is in the Smithsonian's National Air and Space Museum in Washington, where its wooden frame is still the one that flew.

## How it works

Three controls steer an airplane, and the Flyer has all three. The **elevator** in front points the nose up or down. The **wings** twist to roll it left or right. The **rudder** at the back keeps the nose from swinging the wrong way in a turn. Try them under **Moving parts** in Explore.

Set **Engine** to Running to follow the power. The crankshaft turns two chains, and each chain turns a propeller behind the wings. The engine turns nearly three times for each turn of a propeller, because big propellers push better when they turn slowly. The model runs far slower than the real one, which turned its propellers about 350 times a minute.

Set **Fabric** to Off to see the ribs and spars. The wings are light and hollow, and the wires do much of the work of holding them in shape.

## How this model was made

The Smithsonian has laser-scanned the real Flyer and released the scan free of copyright. The struts, engine castings, propellers and wires here are the scan's own shapes, and the wings, elevator and chain links are fitted to its surfaces. The museum shows the aircraft leaning slightly with its controls turned, so we straightened it and set the controls level. The ribs, pistons, crankshaft, flywheel, rail and sand were modeled by hand. The scan has no color, so colors come from the Smithsonian's photos.

The model shows the Flyer as it stood on December 17, 1903. The engine case, crankshaft, flywheel and propellers on the museum aircraft are replacements fitted in 1916, and their shapes may differ a little from the 1903 parts.
