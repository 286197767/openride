"""Every enclosure dimension, in mm. Change numbers here only; enclosure.py derives the rest.

Frame: x to the right and y up as seen from the screen side (the rider), z out of the screen.
x = y = 0 is the board centre, z = 0 is the outside of the back cover.
Board outline, key, LED, ALS, GNSS patch, USB-C and speaker-pad positions are read from the PCB (board.py),
not repeated here.
"""

BOARD_PCB = "../mainboard/mainboard.kicad_pcb"
FOREHEAD = 22.0          # board top edge to screen top (PROTOTYPE 12.2)

# --- part heights over the board (待核 until each part is chosen; the fit test uses the PCB courtyards) ---
F_HEIGHTS = [  # (footprint name contains, height on the F side, which faces the back)
    ("USB_C", 3.3, "XUNPU TYPEC-315DSL, v0.1 value"),
    ("JST_PH", 4.3, "PH 2.0 SMD side entry, 待核"),
    ("TestPoint", 0.0, "bare pads: debug spring pins and test points"),
    ("NPTH", 0.0, "locating hole: the post pin goes into it"),
    ("Fiducial", 0.0, "bare copper dot"),
    ("NetTie", 0.0, "copper only"),
    ("Garmin_D52M", 2.5, "D52M, 待核 (U22)"),
    ("LC29H", 2.5, "LCC module, 待核"),
    ("Antenna", 0.1, "PCB trace antenna: kept as a thin solid so no post or rib lands on it"),
]
B_HEIGHTS = [            # B side faces the rider
    ("GNSS_Patch", 4.0, "18 x 18 ceramic patch, thickness 待核 (U23)"),
    ("LED_RGB_SideView", 1.0, "side-view RGB LED, 待核 (U23)"),
    ("ALS", 0.7, "ambient light sensor, 待核 (U23)"),
    ("Speaker_Pads", 0.0, "pads only"),
]
DEFAULT_H = 2.0          # any part on either side not listed above (passives, ICs, switches, connectors)
FRONT_PARTS_H = 4.5      # gap between battery and board F face, sized by the tallest F part under the battery

BATTERY = (40.0, 62.0, 8.0)  # Ufine UFX804060, BOM Q8; in the screen zone behind the board, not under the ends
BATTERY_Y = -5.0
FOAM = 0.5               # foam pad between battery and back cover
SCREEN = (50.5, 69.7, 2.5)   # KD028QVRMD073 module, outline drawing (50.50 x 69.70 +-0.2)
ACTIVE = (43.2, 57.6)        # active area, centred left-right (3.65 each side)
ACTIVE_TOP = 3.31            # module top edge to active area; the COG and FPC take the 8.79 mm below it
FIT = 0.3                # clearance per side around board, screen and battery

# --- inner shell (waterproof): front shell + back cover with a face seal ---
WALL = 2.5               # side walls; also the seal land (seal groove sits on its centre line)
FRONT_T = 2.0            # front wall; leaves a 0.8 mm ledge under the lens recess
BACK_T = 2.5             # back cover plate
EDGE_R = 1.0             # fillet on the front and back outer edges

LENS_T, LENS_MARGIN, LENS_R = 1.0, 2.2, 2.0      # 1.0 mm PC (AR coated) glued into a front recess
APERTURE_MARGIN = 0.6

SEAL_CORD = 1.0          # silicone cord in a face groove on the back cover, under the wall centre line
SEAL_GROOVE_W, SEAL_GROOVE_D = 1.3, 0.75         # ~25 % squeeze
SEAL_TO_INSERT = 0.55    # plastic between seal groove and insert hole
SCREW_CLEAR, INSERT_D, INSERT_L = 2.3, 3.2, 3.5  # M2 x 6 pan head into M2 x 3 heat-set inserts
SCREW_HEAD_D, SCREW_HEAD_H = 4.0, 1.4
SCREW_BOTTOM_X = 16.0    # bottom end: 2 screws either side of K4; top end: 1 screw between the top LEDs
SIDE_SCREWS_Y = (25.0, -4.0, -32.0)  # bosses beside the battery, below the F-side parts zone
SIDE_BOSS_L = 10.0
SCREW_PITCH_MAX = 40.0   # max gap between neighbouring screws round the seal; rule of thumb, 待核 in the soak test

POST = 3.0               # back-cover posts press the board F face at spots free of parts
POSTS = [(-16.5, 43.0), (16.5, 43.0), (-7.0, -49.5), (5.0, -49.5)]
RIB = 2.0                # front-shell ribs press the board B face opposite the forehead posts
RIBS = [(-16.5, 42.5), (16.5, 42.5)]

USB_OPEN = (12.8, 6.8, 2.0)      # opening for a cable overmold: length along y, height along z, corner radius
USB_H = 3.3

# keys (docs/design/ui.md 00-keys): side-push switches at the board edge, plungers with a 2 x 1 O-ring each
KEY_BORE, KEY_CAP_D, KEY_BOSS_D, KEY_BOSS_H, KEY_CAP_DEPTH = 4.0, 7.0, 9.0, 2.0, 1.2
KEY_ACT_Z = 0.8          # switch actuator centre below the board F face (EVQP7C class, 待核 U21)
KEY_GAP = 0.05           # plunger tip to actuator at rest
KEY_PRESS = 0.35         # cap stroke before it bottoms: gap + switch travel ~0.25 (待核 U21) + margin
PLUNGER_SHAFT, PLUNGER_GROOVE_D, PLUNGER_GROOVE_W = 3.8, 2.3, 1.3

# light windows in the inner shell: clear PC strips glued into pockets on the inside of the wall
WIN_H, WIN_PAD, WIN_T = 2.0, 3.0, 1.0            # slot height, length beyond the outer LEDs, strip thickness
WIN_LAP = 0.9            # clear strip overlap round the slot on each side
ALS_HOLE, ALS_WIN_D, ALS_WIN_T, ALS_TUBE = 1.5, 4.5, 1.0, (5.0, 6.6)   # front-wall hole, clear disc d and thickness, light-shield tube ID/OD
VENT = (-16.5, 36.0, 2.0, 6.0)   # barometer vent: x, y, hole d, ePTFE membrane pocket d (front wall, under the nameplate)

# speaker (未选型, U23/U24): placeholder envelope; outlet below the screen, facing the rider and tilted down
SPEAKER = (13.0, 8.0, 3.0)
SPEAKER_XY = (-1.0, -47.0)       # over the pads (J9), clear of both 2.4 GHz antenna keepouts
SPK_GASKET = 0.5                 # foam ring between speaker face and front wall: the front chamber
SPK_FRAME = 0.8                  # frame round the speaker, separates front and back chambers
SPK_RIM = (-17.5, 6.5, -41.5, 1.0)   # back-chamber box: x0, x1, top y, wall; closes on the board through foam
RIM_FOAM = 0.3
OUTLET = (7.0, 0.8, (-1.6, 0.0, 1.6), 30.0)  # slot length along x, width, offsets along y, tilt down (deg)
MEMBRANE_POCKET = (11.0, 6.0, 0.3)
SPK_BACK_MIN = 0.4               # cm3, placeholder floor: replace with the chosen speaker's required back volume (E10)

# --- outer parts: light edge (official default, smoked translucent) and mood nameplate ---
LE_T = 3.5               # light edge thickness beyond the inner shell
LE_FLANGE, LE_FLANGE_T = 1.5, 0.8    # flange over the nameplate edge
LE_LIP = (0.8, 0.8)      # visor lip on the outer edge: width, height above the emitting face
LE_DIVIDER = 0.8         # slots between the zones, filled with an opaque divider (light.md 10.1)
HOOK = (0.8, 2.5, 2.0)   # snap hook at each end of the light edge: depth into the notch, length along y, height
NP_Y0 = 29.7             # nameplate retaining ridge starts here (above the lens recess, which follows the active area up)
NP_T, NP_THIN, NP_TONGUE_T = 1.6, 0.8, 0.8
NP_TEXT, NP_TEXT_SIZE, NP_TEXT_Y, NP_RELIEF = "OPENRIDE", 3.5, 53.5, 0.4   # text: change freely; relief > 0 raised
NP_HOLE_ALS, NP_HOLE_VENT = 3.0, 2.5

# Garmin quarter-turn, device (male) side. Garmin publishes no drawing; community measurements:
# kapycad.com/en/learn/standards/garmin-quarter-turn, github.com/gazhay/quickturnScad (CC0).
MOUNT_Y = 0.0
MOUNT_NECK_D, MOUNT_NECK_H = 25.0, 3.0
MOUNT_TAB_SPAN, MOUNT_TAB_T, MOUNT_TAB_DEG = 28.4, 1.75, 40.0
MOUNT_ROOT_R = 0.5       # fillet where the neck meets the cover; larger eats the cradle lips' space

MATERIAL = "ASA"         # inner shell and mount, light colour on the front (thermal audit: black front shell 85 °C at 60 °C
                         # ambient in sun); light edge PC only (PETG ~70 °C), nameplate ASA or PC, never PLA
POST_PIN = (1.4, (1, 2))  # locating pin diameter on posts 1 and 2, into the board's 1.6 mm NPTH holes (dft F5)
