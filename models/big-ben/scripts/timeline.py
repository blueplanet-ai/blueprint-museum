"""Write timeline.json: nine steps from the falling weight to the last stroke of twelve.

    python scripts/timeline.py      (after export_web.py: it reads the object names from web/model.glb)

Nothing here is keyed in Blender. Each step names a time of day, and the site's clock runs from there
(src/scripts/viewer/clockwork.ts). This script only turns "what each step shows" into the list of frames
in which every object is visible."""

import json
import os
import struct

DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP = 80                                                      # frames between the steps, as in the other timelines

CLOCK = ("Clock_", "Motion_Dial_Rod", "Motion_Beams")
BELLS = ("Bell_", "Hammer_", "Belfry_", "Wires_")
DRIVE = ("Clock_", "Motion_", "Dial_", "Hand_")

PHASES = [
    dict(year="11:57:00", short="The weight", at="11:57:00", shows=CLOCK, seconds=14, date="Three minutes to noon", title="1. A weight wants to fall",
         desc="The Great Clock has no engine. Each of its three machines is driven by an iron weight on a steel cable, wound around a drum. The middle weight pulls on the time train, all day and all night. Left to itself it would drop in moments, so something has to hold it back.",
         bullets=["The three weights are nearly 2.5 tonnes together", "The time train needs the smallest one, because it only turns the hands", "The two outer machines are standing still, waiting"],
         caption="The clock from the front. The weights hang from their pulleys below the frame.",
         view=([1.8, 11.9, 7.6], [0, 10.3, 0]), phone=([2.2, 12.3, 10.6], [0, 10.1, 0]),
         callouts=[("Time weight", "Clock", [0.05, -2.4, -0.45]), ("Strikes the hour", "Turn_Strike_Great", [0, 0.45, 0]), ("Plays the quarters", "Turn_Quarter_Great", [0, 0.45, 0])]),
    dict(year="11:57:20", short="The tick", at="11:57:20", shows=CLOCK, seconds=14, date="Two and a half minutes to noon", title="2. One leg at a time",
         desc="The escapement holds the time train back. Its wheel has three long legs on each side. A leg rests against a stop on one of two arms. When the pendulum pushes that arm away, the leg slips free, the wheel turns a sixth of a turn, and the next leg is caught by the other arm. That is the tick.",
         bullets=["One tick every two seconds, 43,200 a day", "A small fan on the same shaft softens each stop", "Denison invented this escapement for this clock"],
         caption="The escapement from behind: the wheel with its legs, and the two long arms on either side of the pendulum rod.",
         view=([-0.75, 11.72, -2.3], [-0.55, 11.72, -1]), phone=([-0.7, 11.72, -2.5], [-0.55, 11.72, -1]),
         callouts=[("Escape wheel", "Turn_Going_Escape", [0, 0.25, -0.6]), ("Gravity arm", "Swing_Arm_Right", [0.12, -0.62, -1.5])]),
    dict(year="11:57:40", short="The push", at="11:57:40", shows=CLOCK, seconds=14, date="Just over two minutes to noon", title="3. The pendulum gets its push",
         desc="A pendulum slows down unless something pushes it. At each tick the wheel lifts an arm a little. The pendulum swings out and meets the arm, and on the way back the arm rides on it a little farther than it did going out. The extra weight is the push. It is always the same, even when snow piles up on the hands outside.",
         bullets=["The pendulum weighs 310 kg (680 lb)", "Each swing takes two seconds", "Pennies on its tray adjust the time: one is worth two fifths of a second a day"],
         caption="The pendulum hangs behind the clock and reaches down into the shaft.",
         view=([1.9, 10.7, -6.0], [-0.5, 10.0, -1]), phone=([3.0, 11, -9], [-0.5, 10.0, -1]),
         callouts=[("Bob", "Swing_Pendulum", [0, -3.9, -1.5]), ("Pennies", "Swing_Pendulum", [0.14, -1.66, -1.5])]),
    dict(year="11:59:14", short="The hands", at="11:59:14", shows=DRIVE, seconds=16, date="46 seconds to noon", title="4. One clock, four dials",
         desc="The time train turns an upright rod once an hour. At the top, a bevel gear passes the turn on to four long rods, one for each side of the tower. Behind each dial a few more gears slow it down twelve times for the hour hand. All eight hands creep up on twelve together.",
         bullets=["The minute hands are 14 ft (4.2 m) long", "With their balance weights, the hour hands are the heavier ones", "The stone tower is hidden here, and the last gears behind each dial are not modeled"],
         caption="The four dials and the rods that drive them, without the tower.",
         view=([11, 17.5, 15.5], [0, 12.4, 0]), phone=([14, 19, 21], [0, 12.4, 0]),
         callouts=[("Bevel gears", "Turn_Dial_Rod_East", [0, 0.35, 0]), ("One of four rods", "Turn_Dial_Rod_North", [3.2, 0.15, 0])]),
    dict(year="11:59:32", short="Quarters start", at="11:59:32", shows=CLOCK, seconds=14, date="24 seconds to noon", title="5. The chimes are let go early",
         desc="The tune for the full hour takes over 20 seconds, so it has to start before the hour. A wheel in the time train lifts a lever, and the quarter train is free. Its weight falls, its great wheel turns, and rows of cams on the wheel press the levers down one after another. The big fly on top spins to hold the speed.",
         bullets=["Eight rows of cams, for eight hammers", "The barrel plays the same five changes three times in each turn", "One full turn takes an hour and a half of chimes"],
         caption="The quarter train. Its cams push down the levers on the right.",
         view=([3.0, 13.0, 3.6], [1.4, 11.9, -0.2]), phone=([3.6, 13.6, 6], [1.3, 11.9, -0.2]),
         callouts=[("Cams", "Turn_Quarter_Great", [0, 0.4, -0.9]), ("Fly", "Turn_Quarter_Fly", [0, 1.75, 0])]),
    dict(year="11:59:35", short="Sixteen notes", at="11:59:35", shows=BELLS, seconds=25, date="Almost noon", title="6. Sixteen notes on four bells",
         desc="Wires carry the pull of the levers up through the ceiling to the hammers. Four bells play four groups of four notes. This is the full tune: the first quarter gets one group, the second two and the third three. The tune is older than the clock: it came from a church in Cambridge.",
         bullets=["The bells sound G sharp, F sharp, E and B", "Each bell has two hammers that take turns", "Turn on the bell sounds at the top right to hear it"],
         caption="The four quarter bells hang around Big Ben.",
         view=([5.2, 21.6, 11.6], [0, 20.3, 0]), phone=([6.4, 22, 15], [0, 20.2, 0]),
         callouts=[("G sharp", "Lift_Hammer_1A", [0, 0.5, 0]), ("F sharp", "Lift_Hammer_2A", [0.4, 1.0, 0]), ("E", "Lift_Hammer_3A", [0, 0.5, 0]), ("B", "Lift_Hammer_4A", [0, 0.5, 0])]),
    dict(year="11:59:54", short="The cam", at="11:59:54", shows=CLOCK, seconds=16, date="Seconds to noon", title="7. A hammer already lifted",
         desc="The first stroke marks the hour, so it has to come within a second. The hour train does the slow work ahead of time: it stopped after the last hour with the hammer already raised. At the 58th second it is let go. As the clock makes its last tick, the cam slips past the end of the lever, and the hammer falls.",
         bullets=["Ten cams on the great wheel, one for each blow", "Each cam lifts a 200 kg hammer by about 13 inches", "A blow every four and a half seconds"],
         caption="The hour train, with its ten cams around the great wheel and the lever at the left.",
         view=([-2.9, 12.9, 3.3], [-1.45, 11.8, -0.3]), phone=([-3.7, 13.4, 5.6], [-1.4, 11.75, -0.3]),
         callouts=[("Lever", "Lift_Strike_Lever", [0.35, 0.05, -1.2]), ("Cams", "Turn_Strike_Great", [0, 0.42, -0.9])]),
    dict(year="12:00:00", short="Big Ben", at="11:59:57", shows=BELLS, seconds=22, date="Noon", title="8. Big Ben sounds",
         desc="The hammer drops onto the rim of the bell, and it is twelve o'clock. The sound is low and a little rough, because the bell has been cracked since 1859. It was turned so that the hammer strikes a sound part of the rim.",
         bullets=["The bell weighs 13.7 tonnes", "It is 2.7 m (9 ft) across and sounds the note E", "Rubber buffers hold the hammer just clear, so the bell can ring on"],
         caption="The hammer of Big Ben, just off the rim of the bell.",
         view=([3.6, 20.3, 6.4], [0.3, 20.2, 0]), phone=([4.6, 20.6, 9], [0.3, 20.2, 0]),
         callouts=[("Hammer, 200 kg", "Lift_Hammer_Hour", [1.75, -1.9, 0]), ("The note E", "Bells", [0, 1.4, 1.4])]),
    dict(year="12:00:44", short="The count", at="12:00:42", shows=CLOCK, seconds=16, date="44 seconds past noon", title="9. The wheel that counts to twelve",
         desc="The hour train can't tell the time, so a wheel does the counting. It has notches around its rim, set farther and farther apart: one blow, two blows, three, up to twelve. A lever rides along the rim. After the twelfth stroke it drops into a notch and the train stops, with the hammer raised for one o'clock.",
         bullets=["78 blows for a full turn, every twelve hours", "The quarter train has a counting wheel of its own", "Then only the pendulum is left moving, until a quarter past"],
         caption="The counting wheel at the front of the hour train.",
         view=([-1.9, 12.1, 2.7], [-1.2, 11.6, 0.3]), phone=([-1.9, 12.2, 3.4], [-1.2, 11.6, 0.3]),
         callouts=[("Counting wheel", "Turn_Strike_Locking", [0, 0.24, 0.2])]),
]


def names():
    with open(os.path.join(DIR, "web", "model.glb"), "rb") as f:
        f.seek(12)
        n, _ = struct.unpack("<II", f.read(8))
        return sorted(o["name"] for o in json.loads(f.read(n))["nodes"] if "mesh" in o)


def main():
    parts = names()
    phases, spans = [], {n: [] for n in parts}
    for i, p in enumerate(PHASES):
        start = 1 + STEP * i
        assert all(any(n.startswith(s) for n in parts) for s in p["shows"]), p["title"]
        for n in parts:
            if n.startswith(p["shows"]):
                if spans[n] and spans[n][-1] == start:
                    spans[n][-1] = start + STEP
                else:
                    spans[n] += [start, start + STEP]
        phases.append({
            "start": start, "frames": p["seconds"] * 15, "clock": {"at": p["at"]},          # the timeline plays 15 frames a second
            "year": p["year"], "short": p["short"], "date": p["date"], "title": p["title"], "desc": p["desc"], "bullets": p["bullets"],
            "image": f"renders/phase{i + 1:02d}.jpg", "caption": p["caption"],
            "view": dict(zip(("position", "target"), p["view"])), "phoneView": dict(zip(("position", "target"), p["phone"])),
            "callouts": [{"text": t, "object": o, "pos": at} for t, o, at in p["callouts"]],
        })
    last = 1 + STEP * len(PHASES)
    out = {"fps": 30, "finished": 1, "end": last,
           "visibility": [[n, *(s[:-1] + [None] if s and s[-1] == last else s or [last + 1, None])] for n, s in spans.items()], "phases": phases}
    with open(os.path.join(DIR, "timeline.json"), "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(len(phases), "steps,", len(parts), "objects")


main()
