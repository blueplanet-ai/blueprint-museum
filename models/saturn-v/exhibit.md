---
title: Saturn V and Eagle
category: spacecraft
status: published
added: 2026-12-25
year: "1969"
sortYear: 1969
place: Kennedy Space Center, Florida, and the Moon
summary: "Apollo 11's rocket and lunar module, which put the first people on the Moon in July 1969. Open the rocket to find Eagle folded inside."
card: card.jpg
hero: hero.jpg
model: model.glb
timeline: true
scale: "1:1 (1 unit = 1 m)"
hide: [Prop_]
insideHide: [Env_]
ground: [Env_, Prop_Pad, Prop_Land, Prop_Site, Prop_Sea]
terrain: [Env_Moon_Ground]
groundColor: "#7d8266"
goldenStretch: 2
scenes:
  - name: Saturn V
    hide: [Eagle, Env_Moon]
    view: { position: [82, 44, 158], target: [0, 61, 0] }
    section: { axis: z, start: 0.5, camera: { position: [24, 66, 168], target: [0, 65, 0] } }
  - name: Eagle
    hide: [Rocket, Env_Launcher]
    view: { position: [7.6, 3.9, 11.2], target: [0, 2.9, 0] }
    section: { axis: x, start: 0.5, camera: { position: [12.5, 4.6, 3.4], target: [0, 3.2, 0] } }
    backdrop: space
moving:
  - { name: Stages, scene: Saturn V, states: [Together, Apart], objects: [Stack_], frames: [2400, 2430], view: { position: [100, 78, 262], target: [0, 100, 0] } }
  - { name: Escape tower, scene: Saturn V, states: ["On", "Off"], objects: [Tower_], frames: [1, 2], conceal: true }
  - { name: Eagle's cover, scene: Saturn V, states: [Closed, Open], objects: [Hinge_Adapter_], frames: [2400, 2430] }
  - { name: Outer engines, scene: Saturn V, states: [Left, Straight, Right], rest: 1, objects: [Gimbal_F1_], frames: [2400, 2415, 2430] }
  - { name: Hatch, scene: Eagle, states: [Closed, Open], objects: [Hinge_Hatch], frames: [2400, 2430] }
  - { name: Equipment tray, scene: Eagle, states: [Up, Down], objects: [Hinge_Tray], frames: [2400, 2430] }
  - { name: Radar dish, scene: Eagle, states: [Forward, Up], objects: [Hinge_Radar], frames: [2400, 2430] }
  - { name: Upper stage, scene: Eagle, states: [Landed, Liftoff], objects: [Fly_Ascent], frames: [2400, 2430], view: { position: [13, 6.5, 20], target: [0, 7, 0] } }
specs:
  - { label: Rocket height, value: "363 ft (111 m)" }
  - { label: Weight at liftoff, value: "About 6.2 million lb (2.8 million kg)" }
  - { label: Thrust at liftoff, value: "About 7.6 million lb (34 million N)" }
  - { label: First stage, value: "Five F-1 engines, kerosene and liquid oxygen" }
  - { label: Second stage, value: "Five J-2 engines, liquid hydrogen and oxygen" }
  - { label: Third stage, value: "One J-2 engine, able to restart in space" }
  - { label: Eagle's height, value: "22 ft 11 in (7 m), legs out" }
  - { label: Eagle's width, value: "31 ft (9.4 m) across the legs" }
  - { label: Crew, value: "Neil Armstrong, Michael Collins, Buzz Aldrin" }
  - { label: Flight, value: "July 16 to 24, 1969" }
facts:
  - "The whole rocket stood 60 feet taller than the Statue of Liberty. Only the cone at the top, Columbia, came home."
  - "Eagle could only fly in space. With no air to push through, it needed no smooth shape and no seats: Armstrong and Aldrin landed standing up, held by cables."
  - "Parts of Eagle's skin were about as thick as three sheets of kitchen foil."
  - "The black and white patches on the rocket let tracking cameras see how it was turning."
  - "The lower half of Eagle is still at Tranquility Base, with a plaque that reads: “We came in peace for all mankind.”"
  - "Observatories still bounce lasers off the reflector that Aldrin carried out. They show the Moon moving away by about 1.5 inches a year."
parts:
  - name: F-1 engines
    scene: Saturn V
    note: Five engines on a crossed steel and aluminum frame. The outer four swing to steer.
    match: [S1_Engine, S1_Thrust_Frame]
    view: { position: [11, 9, 17], target: [0, 15, 0] }
  - name: First stage tanks
    scene: Saturn V
    note: Kerosene fuel below in orange, liquid oxygen above in blue. Five pipes carry the oxygen straight down through the fuel tank.
    match: [S1_Tank_, S1_Pipes]
  - name: Second stage
    scene: Saturn V
    note: A tall hydrogen tank sits on a squat oxygen tank. One insulated wall is shared by both, to save weight.
    match: [S2_, Ring_]
    glass: [S2_Skin, S2_Interstage, Ring_]
  - name: Third stage
    scene: Saturn V
    note: Hydrogen above, oxygen below, and one engine that could be lit twice.
    match: [S3_]
    glass: [S3_Skin]
  - name: Computer ring
    scene: Saturn V
    note: The rocket's brain, 3 feet tall and nearly 22 feet across, with its electronics bolted around the inside wall.
    match: [IU_]
    glass: [IU_Skin]
    view: { position: [6, 101, 13], target: [0, 97, 0] }
  - name: Eagle, folded for launch
    scene: Saturn V
    note: The lunar module rode with its legs tucked in, inside a cone of four panels.
    match: [In_, Adapter_]
    glass: [Adapter_]
    view: { position: [9, 103, 15], target: [0, 100.5, 0] }
  - name: Columbia
    scene: Saturn V
    note: The crew's cabin, from the Smithsonian's scan of the real one, and behind it the service module with its engine, tanks and fuel cells.
    match: [SM_, CM_]
    glass: [SM_Skin, CM_Shell]
    view: { position: [8, 113, 13], target: [0, 109, 0] }
  - name: Escape tower
    scene: Saturn V
    note: A small, strong rocket that could pull Columbia away from trouble, and the cover that shielded its windows.
    match: [Tower_]
  - name: First stage shell
    scene: Saturn V
    note: The ribbed skin, the four fins and the fairings around the outer engines.
    match: [S1_]
  - name: Crew cabin
    scene: Eagle
    note: Two standing places at the windows, with the computer keyboard between them. The round cover behind is the top of the upper stage's engine.
    match: [Eagle_Cockpit]
    view: { position: [3.4, 7.2, 5.4], target: [0, 4.8, 0.8] }
  - name: Upper stage engine and tanks
    scene: Eagle
    note: One engine with no backup, one fuel tank and one oxygen tank. The fuel was lighter, so its tank sits farther out to keep the balance.
    match: [Eagle_Ascent_Engine, Eagle_Upper_Tanks]
  - name: Landing engine
    scene: Eagle
    note: It could be turned down to about a tenth of full power, so Eagle could hover.
    match: [Eagle_Landing_Engine]
  - name: Landing stage tanks
    scene: Eagle
    note: Two fuel and two oxidizer tanks in a cross, with the engine in the middle.
    match: [Eagle_Lower_Tanks]
  - name: Landing stage and legs
    scene: Eagle
    note: The base, the four legs with crushable struts, the ladder and the porch.
    match: [Eagle_Lower_Body, Eagle_Frame, Eagle_Leg, Eagle_Braces, Eagle_Probe, Eagle_Tray, Eagle_Porch, Eagle_Deflectors]
  - name: Upper stage
    scene: Eagle
    note: The part that flew back up, with 16 small thrusters to steer it.
    match: [Eagle_]
hotspots:
  - label: Five F-1 engines
    scene: Saturn V
    text: "Each F-1 made about 1.5 million pounds of thrust and is still the most powerful single-chamber liquid fuel engine ever flown. Together they burned about 14 tons of propellant every second. The foil wrap kept the engines from being cooked by their neighbors' exhaust."
    object: S1_Engine_1
    marker: [2.6, 26, 5.6]
    moves: { Stages: Apart }
    view: { position: [13, 22, 24], target: [0, 28.5, 0] }
  - label: Hold-down arms
    scene: Saturn V
    text: "Four arms gripped the base of the rocket until all five engines were running at full power, about nine seconds after they lit. The platform is about 160 feet long and carried the rocket from the assembly building to the pad. Its red tower, 380 feet tall, is left out here so you can see the rocket."
    object: Env_Launcher_Hold_Down_Arms
    marker: [4.2, 16.4, 4.2]
    view: { position: [17, 21, 21], target: [0, 16.5, 0] }
  - label: Black and white pattern
    scene: Saturn V
    text: "The patches are not decoration. Cameras on the ground used them to measure how the rocket rolled and turned as it climbed."
    object: S1_Skin
    marker: [3.6, 50, 3.6]
    view: { position: [26, 46, 38], target: [0, 45, 0] }
  - label: Joining ring
    scene: Saturn V
    text: "This ring linked the first two stages. It dropped off 30 seconds after the first stage did, sliding back around the five running engines. Small solid rockets on its sides pushed the stage forward first, to settle the propellants in the tanks."
    object: Ring_Interstage
    marker: [3.6, 56, 3.6]
    view: { position: [16, 60, 24], target: [0, 57, 0] }
  - label: Third stage
    scene: Saturn V
    text: "Its engine fired twice: once to reach orbit, and again more than two hours later to leave for the Moon. The two pods on its sides, with their own small thrusters, kept it steady in between."
    object: S3_Skin
    marker: [2.4, 86, 2.4]
    view: { position: [14, 90, 24], target: [0, 86, 0] }
  - label: Computer ring
    scene: Saturn V
    text: "The black band holds the instrument unit: the computer, gyroscopes, radios and batteries that flew the whole rocket. When lightning struck Apollo 12 during launch, this ring kept steering while Columbia's sister ship lost its instruments."
    object: IU_Skin
    marker: [2.4, 96.7, 2.4]
    view: { position: [10, 99, 16], target: [0, 96.5, 0] }
  - label: Eagle in its garage
    scene: Saturn V
    text: "Eagle rode to space folded up here, standing on its landing stage with its legs tucked in. In flight the four panels swung open and drifted away, and Columbia turned around to pull Eagle out."
    object: In_Eagle_Upper_Shell
    marker: [0, 102, 2.6]
    moves: { Eagle's cover: Open }
    view: { position: [9, 108, 19], target: [0, 101, 0] }
  - label: Columbia
    scene: Saturn V
    text: "The silver cone was home for three men for eight days, and the only part that came back. The white cylinder behind it held the engine, oxygen, water and power. You can see the real Columbia at the National Air and Space Museum."
    object: CM_Shell
    marker: [0.9, 111.6, 1.1]
    moves: { Escape tower: "Off" }
    view: { position: [6, 113, 12], target: [0, 109.6, 0] }
  - label: Escape tower
    scene: Saturn V
    text: "If the rocket had failed, this tower would have yanked Columbia away with more thrust than the rocket that put the first American in space. It was dropped once the second stage was running well."
    object: Tower_Escape
    marker: [0, 118.5, 0.3]
    view: { position: [9, 117, 18], target: [0, 115, 0] }
  - label: Hatch and porch
    scene: Eagle
    text: "The square hatch is just 32 inches wide. Armstrong and Aldrin had to kneel and back out through it in their bulky suits, onto the porch and down the ladder."
    object: Eagle_Hatch
    marker: [0, 3.95, 1.6]
    moves: { Hatch: Open }
    view: { position: [1.7, 4.4, 6], target: [0, 4, 1] }
  - label: Ladder and plaque
    scene: Eagle
    text: "The nine rungs stop well above the footpad, because the leg was meant to squash on landing. Eagle touched down so gently that it didn't, and Armstrong had to jump. The steel plaque behind the rungs is signed by the crew and President Nixon."
    object: Eagle_Leg_1
    marker: [0.1, 2.0, 3.55]
    view: { position: [2, 2.4, 7.4], target: [0, 1.8, 3.2] }
  - label: Triangular windows
    scene: Eagle
    text: "The windows tilt down so the pilots could see the ground. Marks on Armstrong's window, lined up with numbers from the computer, showed where Eagle was about to land."
    object: Eagle_Upper_Shell
    marker: [-0.72, 5.12, 1.72]
    view: { position: [-3, 4.6, 6], target: [-0.5, 5, 1.5] }
  - label: Equipment tray
    scene: Eagle
    text: "Armstrong pulled a ring on his way out and this tray folded down beside the ladder. It held the tools, the sample boxes and the television camera that showed his first step."
    object: Eagle_Tray
    marker: [-1.6, 1.9, 1.6]
    moves: { Equipment tray: Down }
    view: { position: [-5.2, 3, 6.6], target: [-1.6, 1.6, 1.6] }
  - label: Legs
    scene: Eagle
    text: "Aluminum honeycomb inside each leg was made to crush and soak up the landing. The legs rode to the Moon folded in, and the wide gold pads kept Eagle from sinking into the dust."
    object: Eagle_Leg_2
    marker: [3.95, 0.7, 0.1]
    view: { position: [8.2, 1.9, 4.6], target: [3.2, 0.9, 0] }
  - label: Contact probes
    scene: Eagle
    text: "Thin feelers 67 inches long hung below three of the pads. When one touched the Moon, a lamp in the cabin told the crew to stop the engine, and Aldrin called out \"Contact light.\" The probes bent over as Eagle settled. The leg with the ladder had none: the crew asked to have it taken off, because a broken probe could have been in their way on the ladder."
    object: Eagle_Probe_Bent_2
    marker: [3.86, 0.12, -1.0]
    view: { position: [8.4, 1.7, -3.6], target: [3.3, 0.5, -0.5] }
    figure: { file: drawings/probes.svg, alt: "Eagle from the side. Coming down, a thin probe hangs below the pad of a leg without a ladder. After landing, the probe lies bent over on the ground. The ladder leg has no probe." }
  - label: Gold foil
    scene: Eagle
    text: "The crinkled gold and copper sheets are plastic film, thinner than a hair and coated with aluminum. Up to 25 layers kept the heat and cold of space away from the tanks. The black panels guarded against hot thruster exhaust."
    object: Eagle_Lower_Body
    marker: [0.45, 2.3, 2.16]
    view: { position: [3.4, 2.9, 5.6], target: [0.4, 2.3, 1.6] }
  - label: Thrusters
    scene: Eagle
    text: "Sixteen small thrusters in four groups steered Eagle. The dark shields below them were added late, to keep their exhaust off the landing stage."
    object: Eagle_Thrusters
    marker: [1.75, 4.7, 1.75]
    view: { position: [5, 5.6, 5], target: [1.6, 4.4, 1.6] }
  - label: Upper stage
    scene: Eagle
    text: "To leave the Moon, small explosives cut the bolts and cables between the two halves, and this part flew up on its own engine. The landing stage was its launch pad."
    object: Eagle_Upper_Shell
    marker: [2.5, 3.95, 0]
    moves: { Upper stage: Liftoff }
    view: { position: [13, 6.5, 20], target: [0, 7, 0] }
  - label: Flag
    scene: Eagle
    text: "A rod along the top holds the flag out, since there is no wind on the Moon. The rod jammed before it was fully open, which left the ripples you see. Aldrin saw the engine's blast knock the flag over when they left."
    object: Env_Moon_Flag
    marker: [-3.9, 2.1, 7.4]
    view: { position: [-2.6, 2.2, 12.6], target: [-3.6, 1.7, 7.4] }
  - label: Laser reflector
    scene: Eagle
    text: "This tray of 100 glass prisms sends light straight back where it came from. Aldrin set it out near a moonquake detector. Observatories still use it to measure the distance to the Moon to within about an inch."
    object: Env_Moon_Reflector
    marker: [15.72, 0.36, -3.6]
    view: { position: [16.4, 1.35, -1.9], target: [15.5, 0.2, -3.6] }
sources:
  - { title: "NASA: Apollo by the Numbers, Apollo 11 timeline", url: "https://www.nasa.gov/wp-content/uploads/static/history/SP-4029/Apollo_11i_Timeline.htm" }
  - { title: "NASA: Apollo by the Numbers, Apollo 11 ascent", url: "https://www.nasa.gov/wp-content/uploads/static/history/SP-4029/Apollo_11d_Ascent_Phase.htm" }
  - { title: "NASA: 50 years ago, Apollo 11, the journey home", url: "https://www.nasa.gov/history/50-years-ago-apollo-11-the-journey-home" }
  - { title: "arXiv: Long-term Orbit Stability of the Apollo 11 Eagle Lunar Module Ascent Stage (2021)", url: "https://arxiv.org/abs/2105.10088" }
  - { title: "NASA: There and back again, why a blunt shape survives reentry", url: "https://www.nasa.gov/feature/ames/there-and-back-again" }
  - { title: "NASA: 50 years ago, Hornet + 3, the recovery of Apollo 11", url: "https://www.nasa.gov/history/50-years-ago-hornet-3-the-recovery-of-apollo-11/" }
  - { title: "Smithsonian: Apollo 11's flotation collar", url: "https://airandspace.si.edu/collection-objects/apollo-11-flotation-collar/nasm_A19780202000" }
  - { title: "NASA: What Was the Saturn V?", url: "https://www.nasa.gov/learning-resources/what-was-the-saturn-v" }
  - { title: "NASA: Moonport (SP-4204), appendix B, the size of Launch Complex 39", url: "https://www.nasa.gov/wp-content/uploads/static/history/SP-4204/appendixb.pdf" }
  - { title: "NASA: Apollo 11 mission overview", url: "https://www.nasa.gov/missions/apollo/apollo-11-mission-overview/" }
  - { title: "NASA: Blue Marble Next Generation, the Earth map used in the timeline", url: "https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/" }
  - { title: "NASA: CGI Moon Kit, the Moon map used in the timeline", url: "https://svs.gsfc.nasa.gov/4720" }
  - { title: "NASA: Apollo 11 Lunar Surface Journal, the landing", url: "https://www.nasa.gov/wp-content/uploads/static/history/alsj/a11/a11.landing.html" }
  - { title: "NASA: Apollo lunar module landing gear report (TN D-6850)", url: "https://www.nasa.gov/wp-content/uploads/static/history/alsj/tnD6850LMLandingGearSubsytem.pdf" }
  - { title: "NASA: dimensioned drawing of the lunar module", url: "https://commons.wikimedia.org/wiki/File:Engineering_schematic_illustrating_the_dimensions_of_an_Apollo_Lunar_Module_(LROC157_-_LM3view).png" }
  - { title: "Smithsonian 3D: command module Columbia (CC0 scan, used for the cabin and for the scorched outside)", url: "https://3d.si.edu/explore/apollo-11-command-module-columbia" }
  - { title: "Lunar module scan by tushevs (CC BY 4.0, used to check Eagle's shape)", url: "https://sketchfab.com/3d-models/apollo-11-lunar-module-464e8b887cd849e497d96b4c3873c278" }
---

In 1961 President Kennedy asked for a landing on the Moon before the decade was out. No rocket on Earth could send people that far. The Saturn V was designed for the job by a NASA team in Huntsville, Alabama, led by Wernher von Braun, and built by Boeing, North American Aviation, Douglas and IBM. It flew 13 times between 1967 and 1973 and reached orbit every time.

The rocket is mostly fuel tank. Each of its three stages pushed until it was empty and then fell away, so the next had less to carry. At the top rode two spacecraft that could not have looked less alike: Columbia, a smooth cone built to survive the heat of coming home, and Eagle, a spidery box of foil and struts built only for space and the Moon. Grumman's engineers on Long Island spent seven years getting Eagle light enough. They took out the seats, shrank the windows and shaved its skin until it was thinner than a soda can in places.

This model shows Apollo 11 as it stood at the launch pad in July 1969, and Eagle as Armstrong and Aldrin left it in the Sea of Tranquility. The rocket's paint, lettering and flags were placed by measuring NASA's photographs of the rollout. Eagle was built from NASA's dimensioned drawing and the crew's own photographs, and its shape was checked against a scan of a lunar module in the Smithsonian. The inside of Columbia comes from the Smithsonian's scan of the real spacecraft, seen here as it is today, more than half a century after its flight.
