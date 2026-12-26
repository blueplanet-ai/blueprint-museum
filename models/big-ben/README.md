# Big Ben's Clock (Elizabeth Tower, 1859)

The top 54 m of the Elizabeth Tower as it looks since the 2017 to 2022 restoration, with the Great Clock, its pendulum and the five bells inside, at full size. The site shows the tower, the clockwork or the bells with a switch, and the clock runs on London time.

## Where the shapes come from

- **Clock:** Edmund Beckett Denison's plan, published in 1860 (public domain), which has a scale bar and tooth counts. `movement.py` places the wheels in the plan's own coordinates. The build stops if the tooth counts don't give one hour for the minute hands.
- **Escapement, hammers, pendulum:** Denison's book *A Rudimentary Treatise on Clocks, Watches, and Bells*, 1883 edition (Project Gutenberg 17576), figures 24 and 44 and the chapter on the Westminster clock.
- **Changes since 1860:** the plan was checked against two photos of the clock by solving for their cameras. The quarters' counting wheel is smaller now, probably since the repair after the wreck of 1976, and the winding wheels are smaller and stand higher.
- **Big Ben and its hammer:** traced from the Whitechapel foundry's drawing of 1859. Today's hammer is the same kind, but its pin sits farther over than on the drawing.
- **Tower:** photos taken since the restoration. Two of them were matched by solving for the camera, which gave the width of the clock stage (its dials stand about 6.5 m from the middle) and the curve of the spire. Heights are scaled between the dial centers (55 m) and the tip (96.3 m).
- **Dials:** traced from a straight-on photo.
- **What was only looked at:** Parliament's virtual tour showed where hidden parts sit and the colors of the restored clock. It is copyrighted, and none of its pictures or shapes are here.
- **Lettering:** the Latin line uses the typeface UnifrakturCook (`fonts/`, SIL Open Font License).
- **Pictures:** see `photos/CREDITS.md`.

## What is simplified or guessed

- The 1913 electric winder is a plain version of the real one.
- The floor around the pendulum is left out, and the weights are drawn wound nearly to the top.
- Two pinions in the time train have no tooth count on the plan. 12 and 12 gives the right speed.
- The length and place of the crack in Big Ben, the gilded beasts in the corners of the dials, and the bell frame's rivets are approximate.
- The hour hand's gears behind each dial are not modeled.
- The minute hands really step every two seconds, and so do these. The speeds of the bells are close to the real ones: a blow every 4.5 seconds, and the full chimes start 24 seconds before the hour.

## Rebuild

1. `python scripts/build_model.py` writes `big_ben.blend` and `clockwork.json`.
2. `python scripts/export_web.py` writes `web/model.glb`.
3. `python scripts/timeline.py` writes `timeline.json`.
4. `node scripts/stills.mjs` takes the timeline pictures from the site's own viewer (start `npm run dev` first), and `tools/render-thumbnails.py` renders the card and page hero.

The scripts run in Python with the `bpy`, `numpy` and `pillow` packages. `tower.py`, `movement.py` and `bells.py` build the three subjects, with `shapes.py` and `materials.py` shared between them.
