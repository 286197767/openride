"""Every enclosure dimension, in mm. Change numbers here only; enclosure.py derives the rest.

Frame: x to the right and y up as seen from the screen side, z out of the screen.
x = y = 0 is the board centre, z = 0 is the outside of the back cover.
"""

# --- contents (sources: hardware/mainboard/gen.py BOARD, docs/BOM.md, docs/research/*) ---
BOARD_W, BOARD_H, BOARD_T = 50.0, 110.0, 1.6     # gen.py BOARD; 1.6 mm is the JLC default
FRONT_PARTS_H = 4.5      # F-side (faces the back) height allowed over the battery: USB-C 3.3, PH header; 待核
BOARD_PCB = "../mainboard/mainboard.kicad_pcb"   # footprint positions are read from here by test_fit.py
BOARD_CENTRE = (125.0, 155.0)                    # gen.py BOARD (100, 100, 50, 110); front x = 125 - x, y = 155 - y
# v0.1 F-side parts taller than FRONT_PARTS_H: ref: (size x, size y in the front view, height, why it may collide).
# test_fit.py fails if a part without a reason collides, and if a part with a reason no longer does.
TALL_PARTS = {
    **{f"SW{i}": (6.0, 6.0, 6.0, "TS-FS66T is 6 mm tall (LCSC C380990); v0.2 uses side-push switches, E1")
       for i in (1, 2, 3, 4)},
    "J2": (2.54, 12.7, 8.5, "2.54 mm SMD header, pins 8.5 mm (standard, 待核); v0.2 needs a low debug port, E8"),
}
PATCH = (25.0, 25.0, 8.12)   # Taoglas GVLB258.A on the B side (faces the screen), esp32-s31-plan.md
PATCH_XY = (0.0, 40.0)       # board (125, 115) mirrored into the front view
BATTERY = (40.0, 62.0, 8.0)  # Ufine UFX804060, BOM Q8
BATTERY_Y = -8.0             # centred behind the screen; keeps foil out of the GNSS and BLE ends
FOAM = 0.5                   # foam pad between battery and back cover
SCREEN = (50.0, 69.2, 2.5)   # KD028QVRMD073 module, display.md C7; 待核 with the datasheet
SCREEN_Y = -9.6              # board y 130..199.2 mirrored: centre 55 - 64.6
ACTIVE = (43.2, 57.6)        # 2.8" 240x320 active area; assumed centred on the module, 待核
FIT = 0.3                    # clearance per side around board, screen and battery

# --- shell ---
WALL = 2.5               # side walls; also the seal land (seal groove sits on its centre line)
END_WALL = 7.7           # top and bottom walls carry the 4 screws outside the seal line
FRONT_T = 2.0            # front wall; leaves a 0.8 mm ledge under the lens recess
BACK_T = 2.5             # back cover plate
CORNER_R = 6.0           # outer corner radius (front view)
EDGE_R = 1.2             # fillet on the front and back outer edges

# lens: 1.0 mm PC (AR coated) glued into a front recess with 0.2 mm VHB ring
LENS_T, LENS_MARGIN, LENS_R = 1.0, 2.2, 2.0      # margin beyond the active-area aperture
APERTURE_MARGIN = 0.6                            # aperture beyond the active area
GNSS_WINDOW = (28.0, 28.0, 0.4)  # label recess over the patch: no metal paint, decal or insert here

# seal: 1.0 mm silicone cord in a face groove on the back cover, under the side-wall centre line
SEAL_CORD = 1.0
SEAL_GROOVE_W, SEAL_GROOVE_D = 1.3, 0.75         # ~25 % squeeze
SCREW_X = 16.0           # M2 x 6 pan head through the cover into M2 x 3 heat-set inserts
SCREW_CLEAR, INSERT_D, INSERT_L = 2.3, 3.2, 3.5
SCREW_HEAD_D, SCREW_HEAD_H = 4.0, 1.4
# with the 4 end screws alone the 2.5 mm cover bows between them and the long-side seal gets no squeeze.
# Side screws sit in bosses beside the battery (under the board's F-side parts); the seal jogs inside them.
SIDE_SCREWS_Y = (-31.0, -3.0, 25.0)   # clear of the USB-C opening (y 2.6..15.4) on the right
SIDE_BOSS_L = 10.0                    # boss length along y
SCREW_PITCH_MAX = 40.0   # max gap between neighbouring screws round the seal; rule of thumb, 待核 in the soak test
POST = 3.0               # back-cover posts press the board's 4 corners; board needs 3.5 mm F-side keepouts there

# USB-C (XUNPU TYPEC-315DSL, waterproof body): board (4.2, 46) -> right side. Opening fits a cable overmold.
USB_Y = 9.0
USB_OPEN = (12.8, 6.8, 2.0)      # length along y, height along z, corner radius

# keys (docs/design/ui.md 00-keys): side and bottom plungers with a 2 x 1 O-ring each
KEY_BORE, KEY_CAP_D, KEY_BOSS_D, KEY_BOSS_H, KEY_CAP_DEPTH = 4.0, 7.0, 9.0, 2.0, 1.2
KEY_DZ = -2.0            # key axis below the board F face: v0.2 needs side-push switches on the F side
KEY_PRESS = 0.5          # cap stroke before it bottoms in the counterbore
KEY_TRAVEL = FIT         # plunger tip rests at the board edge; v0.2 side switches must overhang it
KEYS = {  # name: (side, position along that side)
    "K1": ("left", 22.0), "K2": ("right", 22.0), "K3": ("right", -15.0), "K4": ("bottom", 0.0),
}
PLUNGER_SHAFT, PLUNGER_GROOVE_D, PLUNGER_GROOVE_W = 3.8, 2.3, 1.3

# barometer vent: ePTFE membrane disc glued inside over a 2 mm hole, below the battery
VENT = (0.0, -47.0, 2.0, 7.0)    # x, y, hole d, membrane pocket d

# Garmin quarter-turn, device (male) side. Garmin publishes no drawing; community measurements:
# kapycad.com/en/learn/standards/garmin-quarter-turn, github.com/gazhay/quickturnScad (CC0).
MOUNT_Y = 0.0
MOUNT_NECK_D, MOUNT_NECK_H = 25.0, 3.0           # gap the cradle lips slide into
MOUNT_TAB_SPAN, MOUNT_TAB_T, MOUNT_TAB_DEG = 28.4, 1.75, 40.0   # tabs along x (Edge style)

MATERIAL = "ASA"   # PETG HDT ~70 °C is marginal for a black case in sun (esp32-s31-plan.md row 354)
