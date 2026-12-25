---
title: Space Shuttle Discovery
category: spacecraft
status: published
added: 2026-12-16
year: "1984–2011"
sortYear: 1984
place: Now at the Smithsonian Udvar-Hazy Center, Virginia
summary: Open the payload bay of the Shuttle that flew the most missions, look into its two-deck crew cabin, and follow Discovery from its 1983 rollout to its last landing in 2011.
card: card.jpg
hero: hero.jpg
model: model.glb
timeline: true
scale: "1:1 (1 unit = 1 m)"
environment: studio
view:
  position: [30, 10, 28]
  target: [0, 5, 0]
hide: [Prop_]
insideHide: [Env_]
ground: [Env_, Prop_Lakebed, Prop_Pad_Surface]
moving:
  - { name: Payload bay doors, states: [Closed, Open], objects: [Doors_], frames: [360, 400] }
  - { name: Robot arm, states: [Stowed, Raised], objects: [Arm_], frames: [400, 445], needs: Payload bay doors }
  - { name: Landing gear, states: [Down, Up], objects: [Gear_], frames: [760, 790] }
  - { name: Drag chute, states: [Packed, Out], objects: [Prop_Drag_Chute], frames: [700, 713], reveal: true }
  - { name: Elevons, states: [Up, Level, Down], rest: 1, objects: [Elevon_Hinge_], frames: [730, 740, 750] }
  - { name: Body flap, states: [Up, Level, Down], rest: 1, objects: [BodyFlap_Hinge], frames: [730, 740, 750] }
  - { name: Rudder, states: [Left, Center, Right], rest: 1, objects: [Rudder_Hinge], frames: [730, 740, 750] }
  - { name: Speed brake, states: [Closed, Open], objects: [Speedbrake_Hinge_], frames: [740, 750] }
  - { name: Main engines, states: [Up, Rest, Down], rest: 1, objects: [Gimbal_SSME_], frames: [730, 740, 750] }
  - { name: OMS engines, states: [Up, Rest, Down], rest: 1, objects: [Gimbal_OMS_], frames: [730, 740, 750] }
section:
  axis: x
  start: 0.82
  camera:
    position: [9, 7, 7]
    target: [-2, 5, 0]
specs:
  - { label: Orbiter length, value: "122 ft (37.2 m)" }
  - { label: Wingspan, value: "78 ft (23.8 m)" }
  - { label: Height on runway, value: "57 ft (17.3 m)" }
  - { label: Payload bay, value: "60 × 15 ft" }
  - { label: Launch stack height, value: "184 ft" }
  - { label: Weight at liftoff, value: "about 4.5 million lb" }
  - { label: Discovery's missions, value: "39 (1984–2011)" }
  - { label: Time in space, value: "365 days, 5,830 orbits" }
  - { label: Crew, value: "Usually 5 to 7, up to 8" }
parts:
  - name: Crew cabin
    note: A pressurized module with two decks. Pilots flew from the flight deck, and the crew ate, slept and worked on the middeck below.
    match: [Cabin_, Window_]
    glass: [Cabin_Pressure_Shell]
    view: { position: [22, 9.5, 8.5], target: [12.4, 5.3, 0] }
  - name: Payload bay and doors
    note: A 60 ft long cargo hold. The doors opened in orbit, and radiators on their inner faces got rid of heat.
    match: [PayloadBay_, Doors_]
  - name: Robot arm
    note: The 50 ft Canadarm, built in Canada, could lift satellites out of the bay and catch them again.
    match: [Arm_]
  - name: Main engines
    note: Three reusable engines burned liquid hydrogen and oxygen from the external tank for the 8½ minute climb to orbit.
    match: [SSME_]
  - name: Orbital maneuvering and thruster pods
    note: Two OMS engines in the tail pods changed orbit and slowed the orbiter for reentry. Small thrusters in the nose and pods steered it.
    match: [OMS_, RCS_]
  - name: Power
    note: Fuel cells under the bay floor combined hydrogen and oxygen to make electricity, and drinking water as a by-product.
    match: [Power_]
  - name: Landing gear
    note: Three gear legs dropped out of the belly seconds before touchdown.
    match: [Gear_]
  - name: Airframe and heat shield
    note: An aluminum airframe covered with silica tiles and blankets. The nose cap and wing edges used reinforced carbon-carbon for the hottest spots.
    match: [Fuselage_, Wing_, Tail_, BodyFlap]
hotspots:
  - label: Cockpit windows
    object: Window_Cockpit
    marker: Marker_Cockpit
    text: Six forward windows, two overhead windows and two aft windows. The aft ones let the crew watch the payload bay while working the robot arm.
  - label: Payload bay doors
    object: Doors_Starboard
    text: The doors had to open within hours of reaching orbit, because their radiators were the orbiter's main way to shed heat.
  - label: Main engines
    object: SSME_1_Center
    marker: Marker_Main_Engines
    view: { position: [-33, 10, 11], target: [-14.5, 6.6, 0] }
    text: Each main engine made about 394,000 lb of thrust at sea level. The engines were inspected and reused after each flight.
  - label: OMS pod
    object: OMS_Pod_Right
    marker: Marker_OMS_Pod
    text: Each pod held one orbital maneuvering engine and a cluster of steering thrusters, with their own propellant tanks.
  - label: Wing leading edge
    object: Wing_Right
    marker: Marker_Wing_Leading_Edge
    view: { position: [7, 8.5, 19], target: [-3.5, 3.4, 7.6] }
    text: The wing edges reached nearly 3,000 °F during reentry and were protected by gray reinforced carbon-carbon panels.
  - label: Nose thrusters
    object: RCS_Forward
    marker: Marker_Nose_Thrusters
    text: Small thrusters around the nose turned the orbiter in space, where its wings and tail could do nothing.
  - label: Main landing gear
    object: Gear_Main_Right
    marker: Marker_Main_Gear
    view: { position: [-10.6, 1.5, -0.6], target: [-5.3, 1.7, 3.5] }
    text: The orbiter landed as a glider at about 215 mph. It had no engine power for a second try.
  - label: Body flap
    object: BodyFlap
    marker: Marker_Body_Flap
    view: { position: [-27, 2.2, 9.5], target: [-14.8, 3.9, 0.6] }
    text: The flap under the engines trimmed the nose angle during reentry and shielded the engines from heat.
facts:
  - The orbiter landed with no engine power. Every landing was a glide, on a descent about seven times steeper than an airliner's.
  - About 24,000 heat shield tiles covered the orbiter, and nearly every one had a different shape and its own part number.
  - The two solid rocket boosters made about three-quarters of the thrust at liftoff. They parachuted into the ocean and were reused.
  - The external tank was the only big part that was not reused. The first two flew painted white, and later tanks were left bare orange to save weight.
  - Five orbiters flew in space, Columbia, Challenger, Discovery, Atlantis and Endeavour. Discovery flew the most missions, 39 of the program's 135.
  - Discovery flew both return-to-flight missions, STS-26 in 1988 after Challenger and STS-114 in 2005 after Columbia.
  - In 1998 Discovery carried John Glenn back into space at age 77, 36 years after his first orbital flight.
  - Fourteen astronauts died in the Challenger accident in 1986 and the Columbia accident in 2003.
sources:
  - title: "Space.com: Shuttle Discovery by the numbers"
    url: https://www.space.com/10938-space-shuttle-discovery-legacy-numbers.html
  - title: "Smithsonian National Air and Space Museum: Space Shuttle Discovery"
    url: https://airandspace.si.edu/collection-objects/space-shuttle-discovery/nasm_A20120325000
  - title: "NASA Kennedy Space Center: Space Shuttle era facts (PDF)"
    url: https://www3.nasa.gov/centers/kennedy/pdf/566306main_shuttle-era-facts.pdf
  - title: "NASA: Space Shuttle program overview"
    url: https://www.nasa.gov/space-shuttle/
  - title: "Historic American Engineering Record TX-116-A: measured drawings of orbiter Discovery (Wikimedia Commons)"
    url: https://commons.wikimedia.org/wiki/File:Starboard_Elevation_-_Space_Transportation_System,_Orbiter_Discovery_(OV-103),_Lyndon_B._Johnson_Space_Center,_2101_NASA_Parkway,_Houston,_Harris_County,_TX_HAER_TX-116-A_(sheet_4_of_14).tif
  - title: "Smithsonian Institution: 3D scan of orbiter Discovery, source of the model's shape and surface (CC0)"
    url: https://sketchfab.com/3d-models/orbiter-space-shuttle-ov-103-discovery-5f7176a2ae284d6b99fc970c9d265c04
  - title: "National Park Service: HAER documentation of NASA's Space Shuttle program"
    url: https://www.nps.gov/articles/000/haer-nasa-documentation.htm
  - title: "ESA: Space Shuttle technical facts"
    url: https://www.esa.int/Science_Exploration/Human_and_Robotic_Exploration/Space_Shuttle/Shuttle_technical_facts
  - title: "Wikipedia: Space Shuttle orbiter"
    url: https://en.wikipedia.org/wiki/Space_Shuttle_orbiter
---

## History

Discovery was the third Space Shuttle orbiter built to fly in space, after Columbia and Challenger. Rockwell International rolled it out of its plant in Palmdale, California, in October 1983. It flew for the first time on August 30, 1984, and over the next 27 years it flew 39 missions, more than any other orbiter.

Discovery launched the Hubble Space Telescope in 1990 and returned to service it twice. It flew both return-to-flight missions after the two Shuttle accidents: STS-26 in 1988, after Challenger broke apart during launch in 1986, and STS-114 in 2005, after Columbia was lost during reentry in 2003. In 1999 it became the first Shuttle to dock with the International Space Station, and it carried John Glenn back into space in 1998.

Discovery landed for the last time on March 9, 2011. In April 2012 NASA's 747 carried it to Washington, D.C., and it went on display at the Smithsonian's Steven F. Udvar-Hazy Center in Chantilly, Virginia, where visitors can see it today.

## How it works

At launch the orbiter rode on the side of the orange **external tank**, with a **solid rocket booster** on each side. The boosters burned for about two minutes and dropped away. The orbiter's three **main engines** kept burning propellant from the tank until it was nearly in orbit, and then the tank fell away and broke up over the ocean.

In orbit the crew opened the **payload bay doors** and used the **robot arm** to move cargo. To come home, the **OMS engines** slowed the orbiter by a few hundred feet per second, and it fell back into the atmosphere belly first. The **heat shield** took temperatures up to about 3,000 °F, and the orbiter then glided to a runway landing.

Switch to **Inside** above to see the two-deck **crew cabin** and the payload bay. The section slider cuts across the orbiter so you can look through the cabin, the bay or the engines.

## Building it

The shape and the surface come from the Smithsonian's 3D scan of Discovery itself, lined up with the Historic American Engineering Record's full-scale drawings. The skin matches the scan to within a few centimeters. The **Timeline** mode follows eight moments in Discovery's career, from its 1983 rollout to its last landing in 2011. Each step also shows a NASA photo of the real event, so you can compare it with the model. Click a picture to see it larger.
