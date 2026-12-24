"""
Shape data for the Space Shuttle model, measured from the Historic American Engineering Record
drawings of orbiter Discovery (HAER TX-116-A, sheets 4, 5, 7 and 10) and the full stack
(HAER TX-116, sheet 3). Those drawings are works of the US government (National Park Service).

Orbiter drawing coordinates, in meters:
    x  aft from the nose tip (the tail tip is at 37.04)
    y  toward port (left wing), 0 on the centerline
    z  up from the ground, with the orbiter standing on its landing gear

build_model.py turns these into Blender coordinates (X forward, Y port, Z up).
"""

# --- Fuselage ------------------------------------------------------------------------------
# Its shape comes from the Smithsonian's 3D scan of Discovery: the nose and cabin (x < 8.8) from
# nose_scan.json, the rest from body_scan.json (see measure_nose.py and measure_body.py).
STATION_CREW_MODULE = (3.9, 8.65)  # Xo 389 to Xo 576
STATION_PAYLOAD_BAY = (8.8, 27.2)  # Xo 582 to Xo 1307: 60 ft
# The back wall behind the engines, (z, x): upright at the bottom, leaning forward toward the top.
BACK_WALL = [(2.5, 32.5), (5.3, 32.5), (6.0, 32.2), (7.9, 31.6), (8.75, 31.5)]

# --- Openings in the nose --------------------------------------------------------------------
# Measured on the Smithsonian's 3D scan of Discovery. Positions on the nose are (x, angle): meters
# aft of the nose tip, and degrees around the body from the top (0) through port (90) to the belly.
# Each opening is on both sides unless its angle is 0.

# Cockpit windows, port side: the edge of the glass opening. Six forward panes in all.
WINDOWS = [
    [(5.35, 6.5), (5.30, 7.1), (5.275, 10.1), (5.29, 12.8), (5.49, 21.8), (5.55, 22.9), (5.91, 18.9),
     (5.94, 15.8), (5.87, 10.1), (5.80, 8.3)],
    [(6.0, 22.0), (5.78, 25.1), (5.68, 26.7), (5.63, 29.5), (5.65, 31.4), (5.89, 43.9), (5.955, 45.3),
     (6.085, 44.5), (6.13, 40.6), (6.205, 35.7), (6.315, 29.5), (6.28, 26.7), (6.11, 22.9)],
    [(6.55, 29.9), (6.46, 30.5), (6.38, 34.9), (6.31, 40.1), (6.21, 45.8), (6.27, 48.7), (6.375, 49.1),
     (6.63, 48.0), (6.89, 46.4), (6.965, 44.5), (6.94, 40.4), (6.88, 32.7), (6.75, 31.1)],
    [(7.87, 4.2), (7.87, 11.5), (7.92, 12.5), (8.34, 12.5), (8.39, 11.5), (8.39, 4.2), (8.34, 3.2), (7.92, 3.2)],  # overhead
]
HATCH_WINDOW = (7.03, 97.5, 0.135, 3.2)  # port side only: x, angle, half length, half angle

# Forward thrusters: opening center (x, angle), half length in x, half width in degrees, skew (x per
# degree), the way the nozzle points (aft, outboard, up) and its depth. Fourteen in all.
NOSE_THRUSTERS = [
    ((1.755, 0.0), 0.300, 6.7, 0.0, (-0.93, 0.0, 0.37), 0.50),    # forward-firing
    ((1.755, 19.4), 0.300, 6.7, 0.0, (-0.93, 0.0, 0.37), 0.50),
    ((2.970, 0.0), 0.120, 4.7, 0.0, (0.0, 0.0, 1.0), 0.38),       # up-firing
    ((2.970, 15.0), 0.120, 4.9, 0.0, (0.0, 0.0, 1.0), 0.38),
    ((2.525, 90.0), 0.130, 9.0, 0.006, (0.0, 0.60, -0.80), 0.42),  # down-firing, angled out
    ((2.890, 91.0), 0.130, 8.2, 0.008, (0.0, 0.60, -0.80), 0.42),
    ((3.265, 80.2), 0.120, 4.1, 0.008, (0.0, 1.0, 0.0), 0.36),    # side-firing
    ((3.318, 92.4), 0.113, 3.9, 0.006, (0.0, 1.0, 0.0), 0.36),
]

# Nose wheel well: x from and to, half width, ceiling height.
NOSE_WELL = {"x0": 0.90, "x1": 3.75, "y": 0.64, "top_z": 4.98}

# --- Wing (top view) -----------------------------------------------------------------------
# Leading edge of the 45 degree main wing and the tip, (y, x). The 81 degree glove ahead of it, and the
# wing's shape in out to y 5, come from body_scan.json.
WING_LE = [(5.9, 21.2), (11.2, 26.5), (11.55, 27.2), (11.8, 28.0), (11.92, 28.9)]
WING_TE_ROOT = (4.15, 31.9)  # elevon trailing edge meets the aft fuselage
WING_TE_TIP = (11.92, 30.7)  # trailing edge sweeps forward about 8 degrees
WING_TIP_Y = 11.92  # 78 ft 1 in span
# The wing's thickness and dihedral (about 5.5 degrees) come from the scan, farther out from wing_scan.json.

# --- Vertical tail (side view) ---------------------------------------------------------------
TAIL_ROOT_Z = 8.75
TAIL_TIP_Z = 16.62  # 54 ft 3.75 in above the ground
# Edges measured on the scan, (z, x). Under the rudder the trailing edge steps back to the drag chute's
# housing, so the center engine has room to swing up.
TAIL_LE = [(8.75, 27.33), (9.2, 27.39), (9.4, 27.48), (9.6, 27.56), (9.8, 27.67), (10.0, 27.82), (10.3, 28.14),
           (16.0, 33.92), (16.2, 34.14), (16.4, 34.42), (16.55, 34.78), (16.62, 35.05)]
TAIL_TE = [(8.75, 31.9), (9.13, 32.0), (9.4, 32.77), (9.95, 32.77), (10.45, 34.3), (10.6, 34.36), (16.2, 37.1),
           (16.4, 37.06), (16.62, 37.0)]
TAIL_HALF_THICKNESS = [(8.75, 0.43), (10.8, 0.38), (13.0, 0.30), (15.5, 0.21), (16.4, 0.17), (16.62, 0.12)]
TAIL_BLUNT = [(8.75, 0.83), (10.2, 0.78), (10.45, 0.55), (10.6, 0.33), (16.62, 0.45)]  # thickness at the back edge, as a share
RUDDER_Z = (10.62, 15.72)

# --- OMS pods --------------------------------------------------------------------------------
# The pods' shape comes from body_scan.json. The housing of the aft thrusters carries on behind each pod
# as a square-edged box: its cross-section's inner and outer sides, (z, y), then the lowest and highest
# point of the box by station, (x, z).
RCS_AFT_INNER = [(6.69, 2.77), (7.22, 2.44), (8.46, 3.10)]
RCS_AFT_OUTER = [(6.69, 2.77), (6.83, 3.10), (7.02, 3.52), (7.2, 3.66), (7.5, 3.80), (7.75, 3.87), (7.95, 3.87),
                 (8.28, 3.80), (8.46, 3.70)]
RCS_AFT_LIFT = 0.23  # the underside slopes up this much per meter
RCS_AFT_BOX = [(32.2, 6.69, 8.46), (33.43, 6.69, 8.46), (33.56, 6.69, 8.2), (33.63, 7.1, 8.05), (33.67, 7.16, 7.78),
               (33.73, 7.34, 7.75), (33.93, 7.34, 7.73)]
# Its thrusters: (opening center, way it points). Four fire outward, three up and three down.
RCS_AFT_THRUSTERS = [((x, 3.9, 7.58), (0.0, 1.0, 0.0)) for x in (32.57, 32.90, 33.22, 33.56)]
RCS_AFT_THRUSTERS += [((x, 3.35, 8.5), (0.0, 0.0, 1.0)) for x in (32.56, 32.89, 33.22)]
RCS_AFT_THRUSTERS += [((x, 3.0, 6.8), (0.0, 0.25, -0.97)) for x in (32.63, 32.96, 33.29)]
RCS_AFT_REAR = [(33.66, 3.12, 7.93), (33.66, 3.50, 7.93)]  # two more fire straight aft, their bells standing out

# --- Engines (aft view and side view) --------------------------------------------------------
# All measured on the Smithsonian's 3D scan of Discovery. The bells point up as well as aft (the
# thrust line ran through the whole stack's center of mass, below the orbiter), and the lower two
# splay outward. pitch > 0 tips the exhaust up; yaw > 0 turns it toward starboard. The center
# engine rests at its published null angle, 16 degrees.
SSME = [("SSME_1_Center", 0.0, 8.287, 34.60, 16.0, 0.0),
        ("SSME_2_Left", 1.58, 5.29, 35.27, 10.0, -3.5),
        ("SSME_3_Right", -1.58, 5.29, 35.27, 10.0, 3.5)]  # name, y, z, exit x, pitch, yaw (deg)
SSME_BELL = [(-3.0, 0.15), (-2.87, 0.25), (-2.75, 0.36), (-2.6, 0.47), (-2.4, 0.575), (-2.2, 0.645), (-2.0, 0.725),
             (-1.8, 0.80), (-1.6, 0.86), (-1.4, 0.915), (-1.2, 0.965), (-1.0, 1.01), (-0.8, 1.05), (-0.6, 1.08),
             (-0.4, 1.11), (-0.2, 1.135), (0.0, 1.165)]  # (distance from the exit plane, outer radius)
SSME_PIVOT = 4.27  # the gimbal bearing is 14 ft ahead of the exit
OMS_ENGINES = [("OMS_Engine_Left", 2.40, 8.79), ("OMS_Engine_Right", -2.40, 8.79)]
OMS_EXIT_X, OMS_PITCH, OMS_YAW_OUT = 33.98, 15.1, 7.0  # the OMS nozzles point up and outboard
OMS_BELL = [(-1.4, 0.18), (-1.3, 0.22), (-1.15, 0.26), (-1.0, 0.31), (-0.85, 0.36), (-0.7, 0.41), (-0.55, 0.45),
            (-0.4, 0.487), (-0.2, 0.53), (0.0, 0.575)]
OMS_PIVOT = 2.2

# --- Body flap (side view) -------------------------------------------------------------------
# A wedge under the engines, level with the belly when it rests; measured on the scan.
BODY_FLAP = {"x": (32.6, 35.0), "top": (3.48, 3.25), "bottom": (2.95, 3.09), "half_width": (3.25, 3.05)}

# --- Landing gear ----------------------------------------------------------------------------
# Measured on the Smithsonian's scan, where the legs carry the orbiter's weight. The drawings show it
# level: on the ground it sits about 4.5 degrees nose-down (LANDED_PITCH_DEG), pivoting on the main wheels.
# Points are (x, z), beside the leg's centerline y unless a half width is given.
LANDED_PITCH_DEG = 4.45
MAIN_GEAR = {
    "pivot": (23.87, 3.12), "y": 3.447, "half_width": 0.62,  # the pins the leg swings on
    "axle_z": 0.853, "wheel_y": 0.455, "wheel_r": 0.565, "wheel_w": 0.40,  # tires 44.5 x 16 in
    "stretch": 0.30,  # how much longer the leg is in the air (its full travel is 16 in)
    "stowed": 103.3,  # degrees it swings forward
    "brace": ((21.92, 4.10), (23.00, 2.65), (23.68, 1.64)),  # drag brace: well, knee, leg
    "lock": ((23.80, 2.88), 0.47),  # lock link: its end on the leg, and the length of each half
    "torque": ((24.00, 1.56), (24.00, 0.93), 0.47),  # torque link: on the leg, on the piston, each half's length
}
NOSE_GEAR = {
    "pivot": (3.56, 3.62), "y": 0.0, "half_width": 0.46,
    "axle_z": 2.27, "wheel_y": 0.28, "wheel_r": 0.405, "wheel_w": 0.235,  # tires 32 x 8.8 in
    "stretch": 0.45,  # of 22 in
    "stowed": 104.0,
    "brace": ((2.35, 4.35), (3.03, 3.36), (3.36, 2.84)),
    "torque": ((3.68, 2.74), (3.68, 2.29), 0.534),
}
# Main wheel wells in the wing's underside: from and to in x and in y, and the ceiling. The door is as big.
MAIN_WELL = {"x": (20.43, 24.30), "y": (2.67, 4.26), "top_z": 4.40}
MAIN_DOOR_HINGE = (0.13, 0.15)  # the door's hinge line: outboard of its edge and above it, on goosenecks
MAIN_DOOR_ROD = (22.25, (4.02, 3.45), 0.30)  # door rod: x, its end in the well (y, z), its distance in from the door's edge

# --- Payload bay doors and robot arm ---------------------------------------------------------
DOOR_HINGE = (2.68, 6.4)  # (y, z) of the hinge lines; doors open 175.5 degrees
ARM_SHOULDER = (11.3, 2.30, 6.75)  # x, y, z of the shoulder joint on the port sill
ARM_UPPER = 6.37  # 20 ft 11 in
ARM_LOWER = 7.06  # 23 ft 2 in
ARM_WRIST = 1.85  # wrist joints and end effector
ARM_RADIUS = 0.165  # 13 in booms

# --- External tank and boosters --------------------------------------------------------------
ET_LENGTH = 46.9
ET_RADIUS = 4.2  # 27.6 ft across
SRB_RADIUS = 1.855  # 12.2 ft across
SRB_LENGTH = 45.5
SRB_OFFSET_Y = 6.36  # 20 ft 10.5 in from the tank's axis
ET_BOTTOM_ABOVE_SRB = 9.7
ORBITER_TAIL_ABOVE_SRB = 2.8
ORBITER_BELLY_GAP = 0.9
