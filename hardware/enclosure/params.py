"""Every enclosure dimension, in mm. Change numbers here only; enclosure.py derives the rest.

Frame: x to the right and y up as seen from the screen side (the rider), z out of the screen.
x = y = 0 is the board centre, z = 0 is the outside of the back cover.
Board outline, key, LED, GNSS patch, USB-C and sensor-hub positions are read from the mainboard PCB, the screen
adapter's outline and light sensor from the adapter PCB (board.py), not repeated here. The speaker spot is typed
here; test_fit checks it covers its spring contacts on the PCB.

Two cases on the same mainboard (OPENRIDE_CASE=28 or 35, build.sh builds both): the 2.8-inch short case and the
3.5-inch long case. The long case is as wide as its panel and runs past the board bottom to hold the a35 adapter
tail with its light sensor and speaker.
"""
import os

BOARD_PCB = "../mainboard/mainboard.kicad_pcb"
ADAPTER_PCB = {"28": "../adapter/a28/a28.kicad_pcb", "35": "../adapter/a35/a35.kicad_pcb"}
ADAPTER_GAP = 3.0        # DF12 mated height: mainboard F face to the adapter's part side (adapter parts face the board)
CASE = os.environ.get("OPENRIDE_CASE", "28")
CASES = {
    # KD028QVRMD073 outline drawing (50.50 x 69.70 +-0.2); active area centred left-right (3.65 each side)
    "28": dict(name="2.8 寸短壳", screen=(50.5, 69.7, 2.5), active=(43.2, 57.6), active_top=3.31, screen_top=22.0,
               patch=18.0, battery=(40.0, 62.0, 8.0), battery_y=-5.0, body_bot=None, fpc="side",
               speaker=(-4.0, -47.0), spk_rim=(-19.5, 3.5, -41.5, 1.0), outlet_x=-7.0, band_symmetric=True),
    # KD035HVRPD288: 52.26 x 80.6 module, 48.96 x 73.44 active area (HVGA 3.5-inch class); top border and thickness
    # 待规格书. Panel spot: mainboard gen.py SCREENS (3.7 mm lower than the 2.8-inch panel, 25 x 25 patch above it).
    "35": dict(name="3.5 寸长壳", screen=(52.26, 80.6, 2.8), active=(48.96, 73.44), active_top=2.0, screen_top=25.7,
               patch=25.0, battery=(40.0, 68.0, 8.0), battery_y=-8.4, body_bot=-73.2, fpc="bottom",
               speaker=(14.6, -67.5), spk_rim=(7.0, 22.5, -62.0, 1.0), outlet_x=12.0,
               band_symmetric=False),  # a35 tail puts the light sensor at x 3.4 and the speaker contacts at x 14: E16
}
C = CASES[CASE]
FOREHEAD = C["screen_top"]   # board top edge to screen top (PROTOTYPE 12.2)

# --- part heights over the board (待核 until each part is chosen; the fit test uses the PCB courtyards) ---
F_HEIGHTS = [  # (footprint name contains, height on the F side, which faces the back)
    ("USB_C", 3.3, "XUNPU TYPEC-315DSL, v0.1 value"),
    ("JST_PH", 4.3, "PH 2.0 SMD side entry, 待核"),
    ("TestPoint", 0.0, "bare pads: debug spring pins and test points"),
    ("NPTH", 0.0, "locating hole: the post pin goes into it"),
    ("Fiducial", 0.0, "bare copper dot"),
    ("NetTie", 0.0, "copper only"),
    ("Ebyte_E73", 2.4, "E73-2G4M54LP, EByte manual"),
    ("LC29H", 2.5, "LCC module, 待核"),
    ("Hirose_DF12", 1.5, "DF12 receptacle: with the adapter's header, 3.0 mm mated (DF12 drawing)"),
]
B_HEIGHTS = [            # B side faces the rider
    ("GNSS_Patch", 4.0, "ceramic patch, PATCH x PATCH, thickness 待核 (U23)"),
    ("Speaker_Pads", 0.0, "pads only"),
]
ADP_HEIGHTS = [          # screen adapter parts, all on the side facing the mainboard (+z)
    ("Hirose_DF12", 1.5, "DF12 header, the other half of the 3.0 mm stack"),
    ("Hirose_FH", 2.0, "panel FPC connector, 待核"),
    ("TestPoint", 0.0, "bare pad"),
    ("ALS", 0.7, "ambient light sensor, 待核 (U23)"),
    ("Speaker_Pads", 0.0, "spring contacts: pads only"),
]
PATCH = C["patch"]       # GNSS patch edge: 18 mm in the short case, 25 mm in the long one (PROTOTYPE 2.6)
DEFAULT_H = 2.0          # any part on either side not listed above (passives, ICs, switches, connectors)
FRONT_PARTS_H = 4.5      # gap between battery and board F face, sized by the tallest F part under the battery (JST PH)
HUB_STRIP, HUB_CRT = 5.2, 0.25   # E73 antenna: top 5.2 mm of the 17.2 mm body (EByte manual); courtyard margin

BATTERY = C["battery"]   # behind the screen only, between the forehead and the chin (BOM Q8)
BATTERY_Y = C["battery_y"]
FOAM = 0.5               # foam pad between battery and back cover (pouch swelling)
SCREEN = C["screen"]
ACTIVE = C["active"]
ACTIVE_TOP = C["active_top"]   # module top edge to active area; the COG and FPC take the rest below it
BODY_BOT = C["body_bot"]       # long case: cavity bottom (before FIT), below the board bottom
FIT = 0.3                # clearance per side around board, screen and battery

# --- inner shell (waterproof): front shell + back cover, radial seal on the cover's spigot ---
WALL = 2.2               # side and end walls (the radial seal needs no face-seal land; the 2.8-inch FPC loop leaves 0.4 mm)
FRONT_T = 2.0            # front wall; leaves a 0.8 mm ledge under the lens recess
BACK_T = 2.0             # back cover plate: flat outside, no boss (the spigot round its edge stiffens it)
EDGE_R = 1.0             # fillet on the front and back outer edges
CORNER_R = (3.0, 4.0)    # front-view corner radii: forehead corners, bottom corners

LENS_T, LENS_MARGIN, LENS_R = 1.0, 2.2, 2.0      # 1.0 mm PC (AR coated) glued into a front recess
APERTURE_MARGIN = 0.6

# radial seal (D7, 2026-12-01): 1.5 mm silicone cord glued into a groove round the outside of the back cover's
# spigot, squeezed against the front shell's inner wall when the cover goes in. Squeeze is set by the gland, not by
# screw force, so two screws are enough. The groove follows the spigot past the two screw bosses (cord glued, so it
# stays in the groove on the concave bends).
SEAL_CS = 1.5
SEAL_GAP = 0.15          # spigot outer face to shell inner face, per side
SEAL_GROOVE_D, SEAL_GROOVE_W = 1.05, 2.0         # radial depth, width along z: 20 % squeeze, 84 % fill
SPIGOT_T, SPIGOT_H = 2.2, 3.6                     # spigot wall thickness and height above the cover plate

# screws (D6): the two mount screws go through the mount and the cover into heat-set inserts in two bosses of the
# front shell beside the battery: the only screws on the back. M2 x 6 pan head, M2 x 3.5 inserts (an M2.5 insert,
# 3.6-4.0 mm hole, leaves too little plastic outside it or pushes the boss into the battery: PROTOTYPE 13.3 E15).
SCREW_CLEAR, INSERT_D, INSERT_L = 2.3, 3.2, 3.5
SCREW_HEAD_D, SCREW_HEAD_H, SCREW_L = 4.0, 1.6, 6.0
SCREW_Y = 0.0            # both screws on this line, mirrored about x = 0
SCREW_SKIN = 1.1         # plastic outside the insert hole; also keeps the head inside the mount's outline
BOSS_WALL = 0.8          # plastic inside the insert hole
BOSS_H = INSERT_L + 1.0
SEAL_BEND_R = 2.0        # rounding of the seal path where it leaves the wall round a boss

POST = 3.0               # back-cover posts press the board F face at spots free of parts
POSTS = [(-15.0, 41.1), (15.0, 40.8), (-9.0, -44.4), (-1.4, -49.6)]   # mainboard gen.py POSTS, front frame
RIB = 2.0                # front-shell ribs press the board B face opposite the forehead posts
RIBS = [(-15.0, 41.1), (15.0, 40.8)]

USB_OPEN = (12.8, 6.8, 2.0)      # opening for a cable overmold: length along y, height along z, corner radius
USB_H = 3.3

# keys (D3, 2026-12-01): slim rectangular caps, slightly proud of the side; side-push switches at the board edge.
# Each key is one TPU 95A print: cap, a membrane that fills the floor of a pocket in the wall and is bonded round its
# edge (RTV silicone: the seal, nothing slides), and a stem through the wall to the switch.
KEY_CAP = (9.0, 2.6, 1.2)        # length along the wall, height along z, thickness
KEY_PROUD = 0.3                  # cap face beyond the wall at rest
KEY_MEMBRANE = 0.5
KEY_CLEAR = 0.15                 # cap to pocket wall, per side
KEY_R = 0.8                      # cap corner radius (rectangular look)
KEY_STEM, KEY_BORE = 1.8, 2.2
KEY_ACT_Z = 0.8          # switch actuator centre below the board F face (EVQP7C class, 待核 U21)
KEY_GAP = 0.05           # stem tip to actuator at rest
KEY_PRESS = 0.35         # cap stroke: gap + switch travel ~0.25 (待核 U21) + margin, taken up by the membrane
KEY_GUIDE = (5.5, 2.5, 6.0)  # guide web for a stem with more than 6 mm of free length (long-case K4): width, thickness

# light windows: clear PC strips glued over slots on the outside of the recessed forehead wall (in the light cavity:
# water pressure presses them on)
WIN_H, WIN_PAD, WIN_T = 2.0, 3.0, 1.0            # slot height, length beyond the outer LED pads, strip thickness
WIN_LAP = 0.9            # clear strip overlap round the slot on each side
WIN_POCKET = 0.3         # locating pocket for the strip in the wall face
# ambient light sensor on the screen adapter (S3): short case through the mainboard's 2 mm hole, long case on the tail
ALS_HOLE, ALS_WIN_D, ALS_WIN_T, ALS_TUBE = 1.5, 4.5, 1.0, (5.0, 6.6)   # front-wall hole, clear disc d and thickness, light-shield tube ID/OD
# barometer vent (D5, hidden): hole on the centre line under the nameplate's top edge, ePTFE disc glued on the
# outside of the sealed wall, air path along a groove to the light cavity and out through the light block's seams
VENT = (0.0, 2.5, 2.0, 6.0, 0.3)  # x, below the board top edge, hole d, membrane d, membrane pocket depth
VENT_GROOVE = (1.5, 0.3)          # air groove in the sealed wall's outer face: width, depth

# speaker (未选型, U23/U24): placeholder envelope; outlet in the chin function band, facing the rider, tilted down
SPEAKER = (13.0, 8.0, 3.0)
SPEAKER_XY = C["speaker"]        # short case: over the mainboard pads (J7); long case: over the a35 contacts (J3)
SPK_GASKET = 0.5                 # foam ring between speaker face and front wall: the front chamber
SPK_FRAME = 0.8                  # frame round the speaker, separates front and back chambers
SPK_RIM = C["spk_rim"]           # back-chamber box: x0, x1, top y, wall; closes on the board (short) or adapter (long)
SPK_BASE = "board" if CASE == "28" else "adapter"   # through foam
OUTLET_X = C["outlet_x"]         # outlet slots: short case mirrored with the light sensor window about x = 0

# module 2.4 GHz antenna (BLE + Wi-Fi, PROTOTYPE 2.7): FPC antenna on the module's IPEX cable, stuck to the inside of
# the bottom end wall below the board, above the seal spigot, far from the GNSS patch. 35 x 6 mm FPC (未选型).
FPC_ANT = (35.0, 6.0, 0.2)       # length along x, height along z, thickness
ANT_CLEAR_BAT = 10.0             # battery foil at least this far from the antenna
ANT_CLEAR_GNSS = 50.0            # GNSS patch at least this far
RIM_FOAM = 0.3
OUTLET = (5.0, 0.8, (-1.6, 0.0, 1.6), 30.0)  # slot length along x, width, offsets along y, tilt down (deg)
MEMBRANE_POCKET = (11.0, 6.0, 0.3)
SPK_BACK_MIN = 0.4               # cm3, placeholder floor: replace with the chosen speaker's required back volume (E10)

# --- outer parts: light block (official default, smoked translucent) and mood nameplate, flush with the shell ---
# Light block (D1, user 2026-12-01): over the forehead (shoulders and top), its outer and front faces continue the
# body's (same outline, same front plane); only the material and thin seams set it apart. It is a cover (front and
# outer side) over a light cavity whose floor and inner wall are the inner shell (white). Ribs from the shell split
# the cavity into three zones and touch the cover's inner faces (no slit in the cover: C1 pending). Held by one hidden
# snap beside each rib; a rail on the cavity floor locates the cover's side wall.
LE_EXTRA = 3.95          # forehead outline beyond the side walls' offset: room for cavity + cover
WALL_LE = 1.2            # recessed forehead wall (carries the windows; the seal is lower down)
LE_CT = 1.5              # cover thickness, front and side (light-uniformity: 1.0-1.5)
LE_D_MIN = 7.0           # LED centre to the cover's outer face, at least (light-uniformity, 2 LEDs per zone)
LE_GAP = 0.15            # block to shell, per side
LE_LIP, LE_LIP_T = 0.6, 0.4      # block lip over the nameplate edge: width, thickness
LE_RIB_T = 1.2           # rib thickness (along x)
LE_SLOT = 0.15           # clearance per side between the locating rail and the cover side
LE_RAIL = (0.8, 0.8)     # rail on the cavity floor: width, height
SNAP_W, SNAP_T, SNAP_D = 2.0, 1.0, 0.3   # snap tab width (radial), thickness (x), hook depth = deflection when fitting
SNAP_HOOK = 1.4          # hook height (z) at the tab tip: lead-in and return faces must not meet
SNAP_RAMP = 30.0         # lead-in angle from the push direction (deg)
SNAP_RETURN = 60.0       # return face angle: the block pulls off by hand at the shoulder seams
SNAP_EPS_MAX = 0.010     # max bending strain (PETG/PC printed, bending across layer lines)
E_BLOCK, MU = 2000.0, 0.3   # PETG modulus (MPa), friction on ASA (rough)
NP_T = 0.8               # nameplate: in a pocket of the front wall, flush with the front
NP_TONGUE = 1.5          # nameplate's lower edge under a lip of the front shell
NP_TEXT, NP_TEXT_SIZE, NP_TEXT_Y, NP_RELIEF = "OPENRIDE", 3.5, 44.0, -0.3   # text: change freely; engraved (< 0)
# light-uniformity estimate (PROTOTYPE 13.4): each LED a point source where its light enters the cavity, Lambert
# receiver on the cover's front face, exp(-d / LE_MFP) loss, min / max along the band's centre line. It ranks layouts;
# absolute numbers come from the Monte Carlo model (docs/research/light-uniformity.md) and the first print.
LE_MFP = 12.0
LE_UNIFORM = {"top": 0.7, "left": 0.42, "right": 0.42}     # floors with all 12 pads fitted
LE_UNIFORM_FIT = {"top": 0.28, "left": 0.6, "right": 0.6}  # floors with the 6 fitted pads (the two outer of each zone)

# Garmin quarter-turn (D6): its own part (mount adapter), swapped for another standard's. Device (male) side, numbers
# from github.com/VoltageSolutions/ControllerCyclingMounts (tested on a genuine cradle; CC-BY-SA, dimensions only) and
# github.com/gazhay/quickturnScad (CC0).
MOUNT_Y = 0.0
MOUNT_BASE = (33.0, 1.0)         # round platform under the neck: d, height
MOUNT_NECK_D, MOUNT_NECK_H = 24.9, 1.8           # neck d; platform face to tab underside (1.5 root - 1.95 tip measured)
MOUNT_TAB_SPAN, MOUNT_TAB_T, MOUNT_TAB_W = 28.6, 1.85, 11.0   # tip to tip, thickness, width (parallel edges)
MOUNT_DETENT = (4.0, 12.0, 1.0, 2.8, 1.0)        # wedge groove along the tabs: r0, r1, width at r0 and r1, depth
MOUNT_ROOT_R = 0.5
MOUNT_T = 3.0            # bar under the platform: screws through it, hollowed from the device side
MOUNT_BAR_H = 10.0       # bar height along y
MOUNT_HOLLOW = (1.8, 1.2)        # pocket depth from the device side, rib and floor thickness

MATERIAL = "ASA"         # inner shell and mount, light colour (white where it lines the light cavity; thermal audit:
                         # black front shell 85 °C at 60 °C ambient in sun); light block PETG or PC (PETG softens
                         # ~70 °C: PC for hot climates); nameplate ASA or PC; keys TPU 95A; never PLA, never PMMA
POST_PIN = (1.4, (1, 3))  # locating pin diameter on posts 1 and 3, into the board's 1.6 mm NPTH holes (dft F5)
