---
title: McLaren MP4/4
category: vehicles
status: published
added: 2026-12-18
year: "1988"
sortYear: 1988
place: Woking, England
summary: Lift the bodywork off the car that won 15 of 16 Grands Prix in 1988, and find the tiny Honda turbo V6, its intercoolers and the seat that laid the driver almost flat.
card: card.jpg
hero: hero.jpg
model: model.glb
timeline: false
scale: "1:1 (1 unit = 1 m)"
environment: showroom
view:
  position: [4.3, 1.8, -3.5]
  target: [0.1, 0.35, 0]
hide: []
insideHide: []
moving:
  - { name: Steering, states: [Left, Center, Right], rest: 1, objects: [Hinge_Steer_], frames: [100, 110, 120] }
  - { name: Wheels, states: [Stopped, Rolling], objects: [Hinge_Spin_], frames: [130, 160], loop: true }
  - { name: Bodywork, states: [On, Off], objects: [Hinge_Cover], frames: [200, 230] }
  - { name: Nose, states: [On, Off], objects: [Hinge_Nose], frames: [240, 265] }
section:
  axis: x
  start: 0.45
specs:
  - { label: Wheelbase, value: "2,875 mm (113 in)" }
  - { label: Track, value: "1,824 mm front, 1,670 mm rear" }
  - { label: Length, value: "about 4.39 m (14 ft 5 in)" }
  - { label: Weight, value: "540 kg (1,190 lb) with no fuel or driver" }
  - { label: Engine, value: "Honda RA168E, 1.5 litre turbo V6" }
  - { label: Power, value: "about 650 to 685 hp at 12,500 rpm" }
  - { label: Gearbox, value: "McLaren 6-speed manual" }
  - { label: Fuel allowed, value: "150 litres per race" }
  - { label: 1988 record, value: "15 wins from 16 races" }
parts:
  - name: Monocoque and nose
    note: A carbon-fibre tub, made by McLaren in its own autoclave, with the driver lying back so far that the car could stand only about 94 cm tall.
    match: [Body_Monocoque, Body_Nose, Body_Windscreen, Body_Mirror]
  - name: Bodywork
    note: One big cover over the engine and sidepods, painted white and red. It came off in one piece to reach the engine.
    match: [Body_Cover_]
  - name: Engine
    note: Honda's RA168E, a 1.5 litre V6 with its cylinders 80 degrees apart and the crankshaft set low to keep the car low.
    match: [Engine_]
  - name: Turbochargers
    note: One turbo on each bank, squeezing the intake air up to the 2.5 bar the 1988 rules allowed.
    match: [Turbo_]
  - name: Intercoolers and radiators
    note: Air from the sidepod inlets passed the water radiators and the intercoolers, which cooled the compressed air before it reached the engine.
    match: [Cooling_]
  - name: Fuel cell
    note: A rubber bag behind the driver's back. The rules allowed only 150 litres for a whole race, so economy mattered as much as power.
    match: [Fuel_]
  - name: Gearbox
    note: A six-speed manual gearbox designed with Pete Weismann, low and compact to match the engine.
    match: [Gearbox_]
  - name: Cockpit
    note: A reclined seat, a suede steering wheel and a gear lever on the right. The driver changed gear by hand all race.
    match: [Cockpit_]
  - name: Wings and floor
    note: A low front wing, a flat floor ending in a diffuser, and a rear wing mounted high, clear of the low engine cover.
    match: [Wing_, Body_Floor, Body_Diffuser]
  - name: Wheels, brakes and suspension
    note: Wishbones at every corner, pullrods at the front and pushrods at the rear, and carbon brakes with two calipers on each wheel.
    match: [Wheel_, Brake_, Suspension_]
hotspots:
  - label: Honda turbo V6
    object: Engine_Covers_Plenum
    marker: Marker_Engine
    view: { position: [0.35, 0.78, -1.5], target: [-0.5, 0.3, 0] }
    moves: { Bodywork: "Off" }
    text: Only 1.5 litres, smaller than many family cars, but it made about 650 horsepower. The bodywork lifts off here to show it.
  - label: Turbocharger
    object: Turbo_Housings
    marker: Marker_Turbo
    view: { position: [-0.1, 0.75, 1.25], target: [-0.3, 0.22, 0.3] }
    moves: { Bodywork: "Off" }
    text: Exhaust gas spun a turbine that drove a compressor on the same shaft, pushing extra air into the engine.
  - label: Intercooler
    object: Cooling_Intercooler
    marker: Marker_Intercooler
    view: { position: [0.75, 0.95, 1.55], target: [-0.05, 0.27, 0.4] }
    moves: { Bodywork: "Off" }
    text: Squeezing air heats it up. The intercoolers in the sidepods cooled it again so the engine could burn more of it.
  - label: Reclined seat
    object: Cockpit_Seat
    marker: Marker_Cockpit
    view: { position: [0.2, 1.95, -0.5], target: [0.36, 0.25, 0] }
    text: The driver lay almost flat, with his feet behind the front axle. That let the whole car sit very low.
  - label: Fuel cell
    object: Fuel_Cell
    marker: Marker_Fuel
    view: { position: [0.5, 0.82, -1.15], target: [-0.12, 0.33, 0] }
    moves: { Bodywork: "Off" }
    text: 150 litres for the whole race. Drivers watched a fuel gauge and sometimes eased off to reach the finish.
  - label: Front suspension
    object: Suspension_Links
    marker: Marker_Front_Suspension
    view: { position: [2.2, 1.15, 0.95], target: [1.42, 0.3, 0.42] }
    text: Pullrods run from the wheels to springs inside the nose, out of the airflow.
  - label: Front wing
    object: Wing_Front
    marker: Marker_Front_Wing
    view: { position: [3.5, 1.0, -1.6], target: [1.95, 0.15, 0] }
    text: A wide main plane with a flap on each side. The team changed its angle to balance the car.
  - label: Rear wing
    object: Wing_Rear_Main
    marker: Marker_Rear_Wing
    text: Mounted high above the low engine cover, it got clean air. The car ran three different wing setups during 1988.
  - label: Gearbox
    object: Gearbox_Casing
    marker: Marker_Gearbox
    view: { position: [-0.6, 0.85, -1.2], target: [-1.25, 0.28, 0] }
    moves: { Bodywork: "Off" }
    text: Six speeds, changed by hand with a lever in the cockpit.
facts:
  - McLaren won 15 of the 16 Grands Prix in 1988. The only one it lost was at Monza, where Senna collided with a backmarker two laps from the end.
  - Ayrton Senna won eight races and his first World Championship in this car. His teammate Alain Prost won the other seven.
  - The MP4/4 started from pole position 15 times.
  - 1988 was the last year of turbo engines in Formula One until 2014. The rules cut the turbo boost to 2.5 bar and fuel to 150 litres to slow them down.
  - Six chassis were built, and all six still exist. Honda keeps one of Senna's at its Collection Hall in Japan.
  - The car is so low that drivers had to lie back in the cockpit, almost flat.
sources:
  - title: "Honda: 1988 McLaren Honda MP4/4"
    url: https://global.honda/en/F1/machine/1988_McLarenHondaMP44/
  - title: "Wikipedia: McLaren MP4/4"
    url: https://en.wikipedia.org/wiki/McLaren_MP4/4
  - title: "Motor Sport, September 2005: X-ray spec, McLaren MP4/4"
    url: https://www.motorsportmagazine.com/archive/page/september-2005/66
  - title: "The Drive: Undressing the Senna-Prost McLaren MP4/4 with the crew that built it"
    url: https://www.thedrive.com/news/undressing-the-senna-prost-mclaren-mp4-4-with-the-crew-that-built-it
  - title: "Ultimatecarpage: McLaren MP4/4 Honda specifications"
    url: https://www.ultimatecarpage.com/spec/343/McLaren-MP4-4-Honda.html
  - title: "ESPN: McLaren MP4/4, the launch of a legend"
    url: https://www.espn.co.uk/f1/story/_/id/22999464/mclaren-mp4-4-launch-legend
  - title: "Wikipedia: 1988 Formula One World Championship"
    url: https://en.wikipedia.org/wiki/1988_Formula_One_World_Championship
---

## History

At the end of 1987 McLaren had a new engine partner, Honda, and one season left before turbo engines were banned. The rules for 1988 squeezed the turbos hard: boost was cut to 2.5 bar and each car could carry only 150 litres of fuel for a whole race.

The car that answered them was designed by Steve Nichols' team, with ideas Gordon Murray had tried on his low-line Brabham. Honda built a smaller V6 with a lower crankshaft, so the whole car could sit lower than any McLaren before it. The driver lay back almost flat to fit under the low bodywork, and the rear wing stood clear above it in clean air.

The car first ran only days before the season began. It then won 15 of the 16 races. Ayrton Senna took eight wins and his first World Championship, clinching it at Suzuka after stalling on the grid and fighting back from 14th. Alain Prost won the other seven. The one race McLaren lost, at Monza, came weeks after Enzo Ferrari's death, and Ferrari finished first and second.

## How it works

Use **Bodywork: Off** in Explore to lift the engine cover and sidepods away. Under them sits the Honda RA168E, a 1.5 litre V6 with a turbocharger on each side. Air enters the sidepod inlets, passes the water radiators and the intercoolers, and reaches the engine through the big black inlet plenum on top.

Behind the driver's back is the fuel cell, a rubber bag that held the 150 litres allowed for a race. The six-speed gearbox sits behind the engine, under the rear wing. Switch to **Inside** to see each of these parts on its own.

This model shows Senna's #12 in plain paint: the white and red-orange colours and the race number, without sponsor logos. The tyres carry their real Goodyear Eagle sidewall lettering.
