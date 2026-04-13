"""
TFT Bot — Board Coordinates (1920x1080 Borderless Windowed)

All coordinates are calibrated for 1920x1080 resolution.
If you play on a different resolution, multiply all values
by (your_width / 1920, your_height / 1080).

Coordinate system: (0,0) = top-left corner of monitor.
"""

# ============================================================
# SHOP SLOTS (5 champion slots at the bottom of the screen)
# ============================================================
# The shop bar is centred horizontally, roughly at Y=1045
# Each slot is approximately 130px wide, spaced evenly

SHOP_SLOT_Y = 1045
SHOP_SLOT_START_X = 595  # Centre of first slot
SHOP_SLOT_SPACING = 145  # Distance between slot centres

SHOP_SLOTS = [
    (SHOP_SLOT_START_X + i * SHOP_SLOT_SPACING, SHOP_SLOT_Y)
    for i in range(5)
]
# Results: [(595,1045), (740,1045), (885,1045), (1030,1045), (1175,1045)]

# ============================================================
# BENCH SLOTS (9 slots below the board, above the shop)
# ============================================================
# Bench is a single row at approximately Y=820
BENCH_SLOT_Y = 820
BENCH_SLOT_START_X = 540
BENCH_SLOT_SPACING = 105

BENCH_SLOTS = [
    (BENCH_SLOT_START_X + i * BENCH_SLOT_SPACING, BENCH_SLOT_Y)
    for i in range(9)
]

# ============================================================
# BOARD HEXES (4 rows × 7 columns hex grid)
# ============================================================
# Row 0 = back row (closest to your side), Row 3 = front row
# Even rows have 7 hexes, odd rows offset by half a hex width
# Approximate hex centre coordinates:

HEX_WIDTH = 105
HEX_HEIGHT = 95
BOARD_TOP_LEFT_X = 420
BOARD_TOP_LEFT_Y = 450  # Row 0 Y

def get_board_hex_coords(row: int, col: int) -> tuple[int, int]:
    """
    Get pixel coordinates for a board hex position.
    row: 0-3 (0=back, 3=front)
    col: 0-6
    """
    if row < 0 or row > 3 or col < 0 or col > 6:
        raise ValueError(f"Invalid hex position: row={row}, col={col}")

    x = BOARD_TOP_LEFT_X + col * HEX_WIDTH
    y = BOARD_TOP_LEFT_Y + row * HEX_HEIGHT

    # Odd rows are offset by half a hex width
    if row % 2 == 1:
        x += HEX_WIDTH // 2

    return (x, y)


# Pre-compute all board positions for quick lookup
BOARD_HEXES = {}
for r in range(4):
    for c in range(7):
        BOARD_HEXES[(r, c)] = get_board_hex_coords(r, c)


# ============================================================
# UI BUTTONS
# ============================================================

# Buy XP button (bottom-left area)
BUY_XP_BUTTON = (390, 1045)

# Refresh shop / Reroll button (next to Buy XP)
REFRESH_SHOP_BUTTON = (390, 985)

# Lock shop toggle
LOCK_SHOP_BUTTON = (330, 1045)

# Player gold display region (for OCR)
GOLD_REGION = (870, 976, 60, 30)  # (x, y, width, height)

# Player level display region
LEVEL_REGION = (360, 976, 30, 25)


def get_shop_slot_center(slot_index: int) -> tuple[int, int]:
    """Get the centre pixel coord of a shop slot (0-4)."""
    if slot_index < 0 or slot_index > 4:
        raise ValueError(f"Invalid shop slot: {slot_index}")
    return SHOP_SLOTS[slot_index]


def get_bench_slot_center(slot_index: int) -> tuple[int, int]:
    """Get the centre pixel coord of a bench slot (0-8)."""
    if slot_index < 0 or slot_index > 8:
        raise ValueError(f"Invalid bench slot: {slot_index}")
    return BENCH_SLOTS[slot_index]
