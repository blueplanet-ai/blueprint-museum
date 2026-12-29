---
title: "Big Ben's Clock"
category: landmarks
status: published
added: 2026-12-26
year: "1859"
sortYear: 1859
place: London, England
summary: "The Great Clock of Westminster, running on London time. Look past its four dials to the gears, the pendulum and the bells, and ring them."
card: card.jpg
hero: hero.jpg
model: model.glb
timeline: true
clockwork: true
scale: "1:1 (1 unit = 1 m)"
groundColor: "#8a8478"
ground: [Env_]
groundLevel: -40.6
insideHide: [Env_]
goldenStretch: 2
scenes:
  - name: Tower
    hide: []
    view: { position: [84, -16, 140], target: [5, 0, 0] }
    section: { axis: z, start: 0.55, camera: { position: [-46, 0, 131], target: [0, 6, 0] } }
  - name: Clockwork
    hide: [Env_, Tower_, Dial_, Hand_, Room_, Bell_, Hammer_, Belfry_, Roof_, Lantern_, Wires_, Motion_Front_Beams]
    view: { position: [2.6, 13.5, 8.0], target: [0, 11.4, 0] }
    section: { axis: z, start: 0.5, camera: { position: [1.6, 12.4, 7.4], target: [0, 10.8, 0] } }
  - name: Bells
    hide: [Env_, Tower_, Dial_, Hand_, Roof_, Lantern_, Room_, Clock_, Motion_]
    view: { position: [5.6, 21.4, 12.4], target: [0, 19.6, 0] }
    section: { axis: z, start: 0.5, camera: { position: [4.5, 21.6, 11], target: [0, 20.2, 0] } }
specs:
  - { label: Tower height, value: "316 ft (96.3 m)" }
  - { label: Stairs, value: "292 steps to the dials, 334 to the bells" }
  - { label: Dials, value: "Four, each about 23 ft (7 m) across" }
  - { label: Minute hands, value: "14 ft (4.2 m), copper sheet" }
  - { label: Hour hands, value: "9 ft (2.7 m), gunmetal" }
  - { label: Clock, value: "About 5 tonnes, in a frame 15½ ft (4.7 m) long" }
  - { label: Pendulum, value: "14 ft (4.4 m), 680 lb (310 kg)" }
  - { label: Beat, value: "One tick every 2 seconds" }
  - { label: Big Ben, value: "13.7 tonnes, 9 ft (2.7 m) across, note E" }
  - { label: Quarter bells, value: "Four, 1 to 4 tonnes" }
  - { label: Started, value: "May 31, 1859" }
facts:
  - "Big Ben is the name of the biggest bell. The tower was called the Clock Tower until 2012, when it was renamed the Elizabeth Tower."
  - "The clock is set with old pennies. Adding one to the pendulum makes the clock gain two fifths of a second in a day."
  - "The clock was finished in 1854, but its tower was not. It ran in the workshop for five years while it waited."
  - "The hour begins at the first stroke of Big Ben. The chimes before it start early, so that they are out of the way in time."
  - "Big Ben has been cracked since 1859. That is part of why it sounds the way it does."
  - "The tips of the minute hands travel about 120 miles (190 km) a year."
parts:
  - name: Clock dials and hands
    scene: Tower
    note: Iron frames filled with white glass. The hands are driven by one clock in the middle.
    match: [Dial_, Hand_]
    glass: [Dial_Glass]
    view: { position: [13, 15, 21], target: [0, 13, 0] }
  - name: The clock and its rods
    scene: Tower
    note: One rod climbs from the clock and four more run out from it, one to each dial.
    match: [Motion_, Clock_]
    view: { position: [8, 16, 15], target: [0, 11.8, 0] }
  - name: Bells and hammers
    scene: Tower
    note: The belfry sits right above the clock room, so wires can pull the hammers.
    match: [Bell_, Hammer_, Belfry_, Wires_]
    view: { position: [9, 23, 17], target: [0, 19, 0] }
  - name: Clock room
    scene: Tower
    note: The clock's own room, and the narrow gap behind the dials where the lamps shine through the glass.
    match: [Room_Walls, Room_Floors, Room_Rail]
    view: { position: [10, 16, 24], target: [0, 13, 0] }
  - name: Stairs
    scene: Tower
    note: A winding stone stair fills one corner. It is 292 steps from the ground to the dials, and tours still climb it.
    match: [Room_Stairs]
    view: { position: [-40, -14, 62], target: [-2, -16, 0] }
  - name: Weight shaft
    scene: Tower
    note: The clock's three weights sink down this shaft as they drive it. They are wound back up three times a week.
    match: [Room_Weight_Shaft]
    view: { position: [30, -14, 66], target: [0, -16, 0] }
  - name: Lift in the air shaft
    scene: Tower
    note: The shaft was built to draw fresh air down into Parliament. The restoration put a lift in it.
    match: [Room_Lift]
    view: { position: [30, -14, 66], target: [0, -16, 0] }
  - name: Floors and brick walls
    scene: Tower
    note: The tower is brick inside, and the stone is its coat. Politicians who broke the rules could be locked in rooms on the lower floors.
    match: [Room_Levels, Room_Brick]
  - name: Lantern
    scene: Tower
    note: The Ayrton Light in the middle burns after dark when Parliament is sitting.
    match: [Lantern_]
  - name: Roofs and spire
    scene: Tower
    note: Cast-iron plates painted a warm gray. Both roofs curve inward, with small gilded leaves up every edge.
    match: [Roof_]
  - name: Stone tower
    scene: Tower
    note: The shaft climbs 154 ft (47 m) in five stages. The clock stage leans out over it, and the open belfry stands on top.
    match: [Tower_]
  - name: Hour striking train
    scene: Clockwork
    note: On the left. Ten cams on its great wheel lift the hammer of Big Ben, one cam for each blow.
    match: [Clock_Strike]
    view: { position: [-2.6, 13, 4.6], target: [-1.2, 11.7, 0] }
  - name: Time train
    scene: Clockwork
    note: In the middle. It turns the hands, and it is the smallest of the three because it does the least work.
    match: [Clock_Going]
    view: { position: [0.6, 12.6, 3.4], target: [0, 11.65, 0] }
  - name: Quarter chimes train
    scene: Clockwork
    note: On the right. Its barrel is studded with cams for eight hammers, two for each quarter bell.
    match: [Clock_Quarter]
    view: { position: [3, 13, 4.6], target: [1.3, 11.8, 0] }
  - name: Pendulum and gravity arms
    scene: Clockwork
    note: The arms push the pendulum with their own weight, so the push is the same whatever the hands are doing.
    match: [Clock_Pendulum, Clock_Arm]
    view: { position: [3.4, 11.4, -7.6], target: [-0.5, 10.1, -1] }
  - name: Weights
    scene: Clockwork
    note: Three weights on steel cable drive the three trains. The real ones hang down a shaft inside the tower. Here they are wound almost to the top.
    match: [Clock_Weights]
  - name: Electric winder
    scene: Clockwork
    note: Added in 1913. Before that, winding the two striking trains by hand took hours, twice a week. Its shape is simplified here.
    match: [Clock_Winder]
  - name: Rods to the dials
    scene: Clockwork
    match: [Motion_]
    note: A bevel gear at the top turns four rods at once, so all four dials agree.
  - name: Frame and piers
    scene: Clockwork
    note: The frame is a pair of iron girders lying on two brick walls. Every wheel can be lifted out without taking the others apart.
    match: [Clock_Frame, Clock_Lettering, Clock_Levers, Clock_Piers]
  - name: Big Ben
    scene: Bells
    note: The hour bell, cast in April 1858.
    match: [Bell_Big_Ben]
    view: { position: [3.4, 20.6, 6.2], target: [0, 20.1, 0] }
  - name: Quarter bells
    scene: Bells
    note: "Four bells tuned to G sharp, F sharp, E and B."
    match: [Bell_Quarter]
  - name: Hammers
    scene: Bells
    note: One for Big Ben and two for each quarter bell.
    match: [Hammer_]
  - name: Wires
    scene: Bells
    note: They run down through the floor to the levers on the clock.
    match: [Wires_]
  - name: Iron frame
    scene: Bells
    note: Riveted arches that carry about 23 tonnes of bells.
    match: [Belfry_]
hotspots:
  - label: The dials
    scene: Tower
    text: "Each dial is an iron frame about 23 ft across, filled with more than 300 pieces of white glass and lit from behind. Every little square around the edge is one minute, and each is about a foot wide. The blue came back in the 2017 to 2022 restoration. The dials had been painted black, probably in the 1930s, to hide the soot."
    object: Dial_Tracery_East
    marker: [0, 14.9, 6.5]
    view: { position: [5, 11.5, 20], target: [0, 13, 5.5] }
  - label: Two kinds of hands
    scene: Tower
    text: "The minute hand is hollow copper sheet, and the hour hand is solid gunmetal. The minute hand moves in small jumps: every two seconds its tip steps forward by about half an inch. The short tails balance the hands so the clock does not have to lift them."
    object: Hand_Minute_East
    marker: [0, 13, 6.85]
    view: { position: [2.6, 13.4, 13.6], target: [0, 13.2, 6] }
  - label: A line in Latin
    scene: Tower
    text: "“Domine Salvam fac Reginam nostram Victoriam primam” runs under every dial. It means “O Lord, keep safe our Queen Victoria the First.”"
    object: Tower_Gilding_East
    marker: [2.4, 8.55, 6.65]
    view: { position: [2, 7.6, 14], target: [0, 8.9, 6] }
  - label: Six red crosses
    scene: Tower
    text: "The shields above each dial carry the cross of St George, for England. Under the roof are the thistle, shamrock, leek and rose, for Scotland, Ireland, Wales and England. The restorers found the old colors under later layers of paint."
    object: Tower_Trim_East
    marker: [0.67, 17.7, 6.7]
    view: { position: [3.4, 18.4, 15.4], target: [0, 18.9, 5.8] }
  - label: The belfry
    scene: Tower
    text: "The bells hang behind these arches. There is no window glass, only mesh to keep birds out, so the sound can travel. Choose Bells at the top left to see inside."
    object: Tower_Stone_East
    marker: [0.6, 21.2, 5.6]
    view: { position: [6, 21, 17.5], target: [0, 20.8, 4.5] }
  - label: The Ayrton Light
    scene: Tower
    text: "The lamp behind this golden arcade is lit after dark whenever the House of Commons or the House of Lords is sitting. The permanent light was installed in 1892. The story goes that Queen Victoria wanted to see from her palace when her lawmakers were at work."
    object: Lantern_Light
    marker: [0, 33, 2.85]
    view: { position: [7, 34, 15], target: [0, 33, 0] }
  - label: A brick tower in a stone coat
    scene: Tower
    text: "Under the carved stone are about 92,000 cubic feet (2,600 cubic meters) of brick, three times as much as the stone. The builders worked from the inside, and steam winches lifted everything up a shaft in the middle, so they needed no scaffolding outside. The restorers replaced many worn stones."
    object: Tower_Shaft_East
    marker: [0, -13.7, 5.6]
    view: { position: [9, -20, 32], target: [0, -13, 0] }
  - label: Narrow windows
    scene: Tower
    text: "These slits light the rooms and the stairs. Eleven floors are stacked inside. Choose Inside and then Section to see them, along with the stairs and the shaft where the clock's weights hang."
    object: Tower_Slits_East
    marker: [1.17, -29, 5.6]
    view: { position: [-8, -34, 30], target: [0, -28, 0] }
  - label: Down on Bridge Street
    scene: Tower
    text: "People pass right under the tower, but a low wall and iron railings keep them off it. The green lamp with three lanterns is like the ones on Westminster Bridge, which starts just past the edge of this scene. The grown-ups here are about 5½ ft tall, so you can judge the tower by them. The ground button hides the street."
    object: Env_Lamp
    marker: [16.4, -36.2, 34.8]
    view: { position: [27, -36, 46], target: [10, -35, 8] }
  - label: Three machines in one
    scene: Clockwork
    text: "The clock is three machines on one frame. The left one strikes the hour, the middle one keeps time, and the right one plays the quarters. Each has its own weight, and the outer two stand still until the middle one lets them go. Press Ring the bells to watch them."
    object: Clock_Frame
    marker: [0, 11.12, 0.5]
    view: { position: [0.3, 12.6, 6.6], target: [0, 11.2, 0] }
  - label: The escapement
    scene: Clockwork
    text: "This is the part that ticks. A wheel with three long legs on each side is caught by one arm, then the other, and turns a sixth of a turn every two seconds. Edmund Beckett Denison, a lawyer, invented it for this clock. It keeps wind and snow on the hands from disturbing the pendulum, and it was copied in big clocks around the world."
    object: Clock_Going_Escape
    marker: [-0.42, 11.98, -1.05]
    view: { position: [-0.75, 11.72, -2.25], target: [-0.55, 11.74, -1] }
  - label: The pendulum
    scene: Clockwork
    text: "It is 14 ft long, weighs 680 lb, and takes two seconds for each swing. The rod is a zinc tube between two iron parts. When the air warms up, the iron grows down and the zinc grows up, so the pendulum keeps its length."
    object: Clock_Pendulum_Rod
    marker: [-0.56, 8.3, -1.27]
    view: { position: [2.6, 10.6, -7.4], target: [-0.5, 9.9, -1] }
  - label: Pennies
    scene: Clockwork
    text: "A small stack of old pennies sits on a tray on the pendulum. Each one raises the center of its weight a little, which makes it swing faster. One penny is worth two fifths of a second a day."
    object: Clock_Pendulum_Rod
    marker: [-0.5, 10.75, -1.12]
    view: { position: [-0.2, 11.0, -2.3], target: [-0.55, 10.62, -1.1] }
  - label: Flies that slow the bells
    scene: Clockwork
    text: "The big paddles above the clock spin only while the bells ring. They push against the air and keep the falling weights from running away. In 1976 the shaft that drives the right one broke, and the chimes ran wild until the machine tore itself apart."
    object: Clock_Quarter_Fly
    marker: [0.84, 14.1, -0.39]
    view: { position: [3.4, 14.2, 7.2], target: [0.2, 13.0, -0.3] }
  - label: A wheel that counts
    scene: Clockwork
    text: "The notches on the rim of this wheel are spaced for one blow, two blows, three, and so on up to twelve. A lever rides on the rim and stops the bell when it falls into the next notch. That makes 78 blows for one turn, every twelve hours."
    object: Clock_Strike_Locking
    marker: [-1.2, 11.58, 0.66]
    view: { position: [-1.7, 12, 2.5], target: [-1.2, 11.6, 0.4] }
  - label: The dial on the clock
    scene: Clockwork
    text: "The clock keeper sets the time here, since the big dials can't be seen from this room. The wheel beside it turns once a day."
    object: Clock_Going_Minute_Dial
    marker: [-0.36, 11.49, 0.58]
    view: { position: [0.3, 11.9, 2.2], target: [0, 11.5, 0.4] }
  - label: The maker's name
    scene: Clockwork
    text: "The gold letters say that the clock was made in 1854 by Frederick Dent, from the designs of Edmund Beckett Denison. Denison was a lawyer who designed clocks as a hobby, and he quarreled with nearly everyone involved."
    object: Clock_Lettering
    marker: [0.6, 11.1, 0.47]
    view: { position: [-0.6, 11.7, 4.4], target: [-0.1, 11.1, 0.4] }
  - label: Big Ben
    scene: Bells
    text: "The great bell weighs as much as two elephants and sounds the note E. It is the second Big Ben. The first was cast in 1856 and cracked during tests a year later, so it was melted down and cast again in Whitechapel, London."
    object: Bell_Big_Ben
    marker: [0.4, 20.35, 0.66]
    view: { position: [2.6, 19.7, 5.6], target: [0, 20.1, 0] }
  - label: The crack
    scene: Bells
    text: "Two months after it first rang in July 1859, the bell cracked. For four years the biggest quarter bell struck the hours. Then the bell was turned a quarter turn, so the hammer hits a sound spot, and a small square was cut out of the rim to stop the crack from growing. How long the crack is here is our guess."
    object: Bell_Big_Ben
    marker: [0.16, 19.5, 1.02]
    view: { position: [0.5, 19.35, 3.2], target: [0, 19.5, 1] }
  - label: The hour hammer
    scene: Bells
    text: "This hammer weighs 440 lb (200 kg). It hangs lifted before the hour, so it only has to fall. Rubber pads catch it so it never rests on the bell. The first hammer was much heavier, and Denison and the bell founders blamed each other for the crack."
    object: Hammer_Hour
    marker: [1.62, 19.6, 0.2]
    view: { position: [2.0, 19.9, 5.2], target: [1.0, 20.1, 0] }
  - label: Two hammers per bell
    scene: Bells
    text: "The tune sometimes plays the same bell twice in a row. A hammer this heavy needs time to rise again, so each quarter bell has two, and they take turns."
    object: Hammer_4A
    marker: [-1.1, 20.6, 2.1]
    view: { position: [0.6, 20.7, 6.4], target: [-1.9, 21, 2] }
sources:
  - title: "Edmund Beckett Denison: A Rudimentary Treatise on Clocks, Watches, and Bells, 1883 edition (Project Gutenberg)"
    url: https://www.gutenberg.org/ebooks/17576
  - title: "Denison's plan of the clock, published 1860 (Wikimedia Commons)"
    url: https://commons.wikimedia.org/wiki/File:Westminster_Clock_%28Big_Ben%29_%E2%80%93_mechanism_plan%2C_c.1854_%28design_by_Edmund_Beckett_Denison%3B_made_by_E_J_Dent%29.png
  - title: "UK Parliament: Big Ben and the Elizabeth Tower"
    url: https://www.parliament.uk/bigben
  - title: "UK Parliament: Elizabeth Tower virtual tour"
    url: https://virtualtours-assets.parliament.uk/elizabeth-tower/index.html
  - title: "UK Parliament: Constructing the most accurate clock in the world"
    url: https://webtest.parliament.uk/about/living-heritage/building/palace/big-ben/building-clock-tower/constructing-the-most-accurate-clock-in-the-world
  - title: "UK Parliament: Building the Elizabeth Tower"
    url: https://webtest.parliament.uk/about/living-heritage/building/palace/big-ben/building-clock-tower/building-elizabeth-tower
  - title: "RIBA Journal: The lift in the Elizabeth Tower"
    url: https://ribaj.com/products/bespoke-lift-big-ben-elizabeth-tower-westminster-london
  - title: "Big Ben and Westminster Palace, 3D scan by eyesCloud3D (Sketchfab, CC BY 4.0), used to check proportions"
    url: https://sketchfab.com/3d-models/big-ben-and-westminster-palace-1ef25e52287e4fa19f967809a591e2af
  - title: "OpenStreetMap: Bridge Street and the foot of the Elizabeth Tower (© OpenStreetMap contributors), for the street's layout"
    url: https://www.openstreetmap.org/#map=19/51.50072/-0.12462
  - title: "ABC News: Inside Big Ben, the bell ringing in New Year's Day"
    url: https://www.abc.net.au/news/2025-12-29/inside-big-ben-the-bell-ringing-in-new-years-day/106172402
  - title: "UK Parliament: Turning Big Ben's clock dials blue"
    url: https://webtest.parliament.uk/about/living-heritage/building/palace/big-ben/elizabeth-tower-and-big-ben-conservation-works-2017-/turning-big-bens-clock-dials-blue
  - title: "MoneyWeek: 5 August 1976, Big Ben breaks down for the first time in 117 years"
    url: https://moneyweek.com/403267/5-august-1976-big-ben-breaks-down-for-the-first-time-in-117-years
  - title: "Wikipedia: Big Ben"
    url: https://en.wikipedia.org/wiki/Big_Ben
---

## History

In 1834 a fire destroyed most of the Palace of Westminster, the home of the British Parliament. The new palace was to have a clock tower, and the Astronomer Royal, George Airy, set a rule for its clock that many clockmakers called impossible: the first stroke of every hour had to be right to within one second.

The winning design came from a lawyer, Edmund Beckett Denison, and the clockmakers Edward Dent and his stepson Frederick built it. The clock started on May 31, 1859. Big Ben first struck the hour on July 11 of that year, and by the end of September it had cracked.

The bells first went out on the radio on the last night of 1923. During the Second World War the dials were dark, but the chimes were still broadcast. The clock's worst day came in August 1976, when a worn shaft broke and the chiming machine wrecked itself. Between 2017 and 2022 the tower was restored from top to bottom, and the whole clock was taken down for the first time.

## How it works

Three weights want to fall. The middle one turns the hands, and the **escapement** holds it back, letting one leg of a wheel pass at each swing of the **pendulum**. In return, the escapement gives the pendulum a tiny push, always the same size.

The two outer weights ring the bells. The wheels of the middle machine trip a lever every quarter of an hour. Then **cams** on the big wheels press down on levers, the levers pull wires that go up through the ceiling, and the wires lift the hammers. When a cam lets go, the hammer falls.

Every wheel here turns at its true speed, worked out from the number of its teeth, and the hands show the time in London right now. Set **Run** to 60× faster to see the slow wheels move. The pendulum keeps its real pace, or it would be a blur. **Ring the bells** jumps to just before the next quarter or hour. The bell sounds are made by the computer from the real notes. They are not a recording.

## How this model was made

The clock follows its designer's own plan, published in 1860, which has a scale bar and the number of teeth on the wheels. His book from 1883 gave the shape of the escapement, the hammers and many sizes. Parliament's virtual tour was used to check where the hidden parts sit, and photos taken since the restoration for the colors. No scan of the clock is public, so everything was modeled by hand.

The tower stands at its full height, 316 ft (96 m). Its carved bands, windows and curved roofs were measured on photos after working out where each camera stood, and a public 3D scan of the whole site was used to check the proportions. The palace that joins the south side is left out.

The street corner follows OpenStreetMap for the distances and photos for the railings, piers and lamps. The people are there for scale. The carving at the very foot of the tower is a guess, because railings hide it in every photo we found.

Some things are simplified. The stairs, floors and shafts are in the right parts of the tower as far as Parliament describes them, but their exact places are our guess, and some inner walls are left out so you can see them. The electric winder is a plain version of the real one. The floor around the pendulum is left open so you can see it. The weights are drawn wound up. Two small gears in the time train have no tooth count on the plan, so theirs are a guess that gives the right speed. The gilded beasts in the corners of the dials are only suggested.
