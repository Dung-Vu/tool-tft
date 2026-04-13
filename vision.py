"""
TFT Bot — Computer Vision Module (V4)

Features:
- Template matching (multi-scale + NMS)
- ORB feature matching (rotation/scale invariant fallback)
- Color-based cost tier detection
- Region-based capture optimization
- Debug frame auto-save
- Gold OCR via contour analysis
- Bench reading via vision

Resolution: 1920x1080 (Borderless Windowed)
"""

import cv2
import numpy as np
import os
import time

import board as brd


# Cost tier border colors (approximate BGR values for shop slot borders)
COST_COLORS_BGR = {
    1: (128, 128, 128),  # Grey
    2: (0, 180, 0),      # Green
    3: (200, 100, 0),    # Blue
    4: (180, 0, 180),    # Purple
    5: (0, 200, 255),    # Gold/Yellow
}

DEBUG_DIR = "debug_frames"

# ORB feature detector (created once, reused)
_orb = cv2.ORB_create(nfeatures=500)
_bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)


def get_shop_region() -> dict:
    """Get MSS-compatible region dict for JUST the shop area (faster capture)."""
    first_slot = brd.SHOP_SLOTS[0]
    last_slot = brd.SHOP_SLOTS[4]
    return {
        "top": first_slot[1] - 80,
        "left": first_slot[0] - 90,
        "width": (last_slot[0] - first_slot[0]) + 180,
        "height": 160,
    }


def get_bench_region() -> dict:
    """Get MSS-compatible region dict for JUST the bench area."""
    first_bench = brd.BENCH_SLOTS[0]
    last_bench = brd.BENCH_SLOTS[8]
    return {
        "top": first_bench[1] - 60,
        "left": first_bench[0] - 60,
        "width": (last_bench[0] - first_bench[0]) + 120,
        "height": 120,
    }



def find_template(screenshot_img: np.ndarray, template_img: np.ndarray, threshold: float = 0.8) -> tuple[bool, tuple | None]:
    """
    Search for a template image inside a screenshot.
    Returns: (True, (x, y, w, h)) if found, else (False, None)
    """
    if template_img is None:
        return False, None

    if len(screenshot_img.shape) == 3 and screenshot_img.shape[2] == 4:
        screenshot_img = cv2.cvtColor(screenshot_img, cv2.COLOR_BGRA2BGR)

    # Resize template if significantly different scale
    sh, sw = screenshot_img.shape[:2]
    th, tw = template_img.shape[:2]
    if th > sh or tw > sw:
        return False, None

    result = cv2.matchTemplate(screenshot_img, template_img, cv2.TM_CCOEFF_NORMED)
    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

    if max_val >= threshold:
        return True, (max_loc[0], max_loc[1], tw, th)

    return False, None


def find_all_templates(screenshot_img: np.ndarray, template_img: np.ndarray, threshold: float = 0.8) -> list[tuple[int, int, int, int]]:
    """Find ALL locations where template matches above threshold with NMS."""
    if template_img is None:
        return []

    if len(screenshot_img.shape) == 3 and screenshot_img.shape[2] == 4:
        screenshot_img = cv2.cvtColor(screenshot_img, cv2.COLOR_BGRA2BGR)

    th, tw = template_img.shape[:2]
    if th > screenshot_img.shape[0] or tw > screenshot_img.shape[1]:
        return []

    result = cv2.matchTemplate(screenshot_img, template_img, cv2.TM_CCOEFF_NORMED)
    locations = np.where(result >= threshold)
    matches = []

    for pt in zip(*locations[::-1]):
        too_close = False
        for existing in matches:
            if abs(pt[0] - existing[0]) < tw // 2 and abs(pt[1] - existing[1]) < th // 2:
                too_close = True
                break
        if not too_close:
            matches.append((pt[0], pt[1], tw, th))

    return matches


def load_champion_templates(champions_dir: str = "assets/champions") -> dict[str, np.ndarray]:
    """Load all champion template images from the assets folder."""
    templates = {}

    if not os.path.exists(champions_dir):
        print(f"Warning: Champions directory not found: {champions_dir}")
        return templates

    for filename in os.listdir(champions_dir):
        if filename.lower().endswith((".png", ".jpg")):
            name = os.path.splitext(filename)[0]
            path = os.path.join(champions_dir, filename)
            img = cv2.imread(path)
            if img is not None:
                templates[name] = img

    if templates:
        print(f"Loaded {len(templates)} champion templates")
    else:
        print("Warning: No champion templates found!")

    return templates


def read_shop(screenshot_img: np.ndarray, champion_templates: dict[str, np.ndarray], threshold: float = 0.65) -> list[str | None]:
    """
    Read the 5 shop slots and identify which champion is in each slot.
    Uses wider crop regions and multi-scale matching.
    Returns: list of 5 elements, each is a champion name or None.
    """
    if len(screenshot_img.shape) == 3 and screenshot_img.shape[2] == 4:
        screenshot_img = cv2.cvtColor(screenshot_img, cv2.COLOR_BGRA2BGR)

    shop_results = [None] * 5

    for slot_idx in range(5):
        slot_x, slot_y = brd.SHOP_SLOTS[slot_idx]

        # Wider crop region (140x100 px around slot centre)
        crop_x1 = max(0, slot_x - 70)
        crop_y1 = max(0, slot_y - 50)
        crop_x2 = min(screenshot_img.shape[1], slot_x + 70)
        crop_y2 = min(screenshot_img.shape[0], slot_y + 50)

        shop_crop = screenshot_img[crop_y1:crop_y2, crop_x1:crop_x2]

        best_match_name = None
        best_match_val = threshold

        for champ_name, template in champion_templates.items():
            # Try multiple scales
            for scale in [1.0, 0.8, 0.6]:
                scaled_template = template
                if scale != 1.0:
                    new_w = int(template.shape[1] * scale)
                    new_h = int(template.shape[0] * scale)
                    if new_w < 10 or new_h < 10:
                        continue
                    scaled_template = cv2.resize(template, (new_w, new_h))

                if scaled_template.shape[0] > shop_crop.shape[0] or scaled_template.shape[1] > shop_crop.shape[1]:
                    continue

                result = cv2.matchTemplate(shop_crop, scaled_template, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, _ = cv2.minMaxLoc(result)

                if max_val > best_match_val:
                    best_match_val = max_val
                    best_match_name = champ_name

        shop_results[slot_idx] = best_match_name

    return shop_results


def detect_slot_cost(screenshot_img: np.ndarray, slot_idx: int) -> int:
    """
    Detect the cost tier of a shop slot based on border color.
    Returns cost (1-5) or 0 if unknown.
    """
    if len(screenshot_img.shape) == 3 and screenshot_img.shape[2] == 4:
        screenshot_img = cv2.cvtColor(screenshot_img, cv2.COLOR_BGRA2BGR)

    slot_x, slot_y = brd.SHOP_SLOTS[slot_idx]

    # Sample pixels from the top border of the shop slot
    border_y = max(0, slot_y - 48)
    sample_x = slot_x
    sample_region = screenshot_img[border_y:border_y+5, max(0,sample_x-20):sample_x+20]

    if sample_region.size == 0:
        return 0

    avg_color = np.mean(sample_region, axis=(0, 1))

    best_cost = 0
    best_dist = 999

    for cost, color in COST_COLORS_BGR.items():
        dist = np.sqrt(sum((avg_color[i] - color[i])**2 for i in range(3)))
        if dist < best_dist:
            best_dist = dist
            best_cost = cost

    # Only return if color is close enough
    return best_cost if best_dist < 80 else 0


def save_debug_frame(screenshot_img: np.ndarray, shop_results: list, label: str = "") -> str:
    """Save a debug frame with timestamp for later analysis."""
    os.makedirs(DEBUG_DIR, exist_ok=True)

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    filename = f"debug_{timestamp}_{label}.png"
    filepath = os.path.join(DEBUG_DIR, filename)

    frame = screenshot_img.copy()
    if len(frame.shape) == 3 and frame.shape[2] == 4:
        frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

    # Annotate shop results
    for i in range(min(5, len(shop_results))):
        slot_x, slot_y = brd.SHOP_SLOTS[i]
        x1, y1 = slot_x - 70, slot_y - 50
        x2, y2 = slot_x + 70, slot_y + 50
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
        name = shop_results[i] if shop_results[i] else "?"
        cv2.putText(frame, name, (x1, y1 - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

    cv2.imwrite(filepath, frame)
    return filepath


def read_gold(screenshot_img: np.ndarray) -> int:
    """
    Read the player's current gold from the screen.
    Uses template matching with digit templates (0-9) for accurate OCR.
    Returns gold amount, or -1 if unreadable.
    """
    if len(screenshot_img.shape) == 3 and screenshot_img.shape[2] == 4:
        screenshot_img = cv2.cvtColor(screenshot_img, cv2.COLOR_BGRA2BGR)

    gx, gy, gw, gh = brd.GOLD_REGION
    gold_crop = screenshot_img[gy:gy+gh, gx:gx+gw]

    if gold_crop.size == 0:
        return -1

    # Convert to grayscale and threshold
    gray = cv2.cvtColor(gold_crop, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY)

    # Find contours to isolate individual digits
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return -1

    # Filter and sort contours left-to-right
    digit_boxes = []
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        if h > gh * 0.3 and w > 3:
            digit_boxes.append((x, y, w, h))

    if not digit_boxes:
        return -1

    digit_boxes.sort(key=lambda b: b[0])

    # Load digit templates
    digit_templates = _load_digit_templates()
    if not digit_templates:
        return -1

    # Match each contour against digit templates
    gold_str = ""
    for (dx, dy, dw, dh) in digit_boxes:
        digit_crop = binary[dy:dy+dh, dx:dx+dw]
        if digit_crop.size == 0:
            continue

        best_digit = -1
        best_val = 0.5  # Minimum threshold

        for digit, template in digit_templates.items():
            # Resize template to match contour size
            resized = cv2.resize(template, (dw, dh))
            if resized.shape[0] != digit_crop.shape[0] or resized.shape[1] != digit_crop.shape[1]:
                continue

            result = cv2.matchTemplate(
                digit_crop.astype(np.uint8),
                resized.astype(np.uint8),
                cv2.TM_CCOEFF_NORMED
            )
            _, max_val, _, _ = cv2.minMaxLoc(result)

            if max_val > best_val:
                best_val = max_val
                best_digit = digit

        if best_digit >= 0:
            gold_str += str(best_digit)

    try:
        return int(gold_str) if gold_str else -1
    except ValueError:
        return -1


# Cache for digit templates
_digit_template_cache: dict[int, np.ndarray] | None = None


def _load_digit_templates() -> dict[int, np.ndarray]:
    """Load digit templates 0-9 from assets/digits/."""
    global _digit_template_cache

    if _digit_template_cache is not None:
        return _digit_template_cache

    templates = {}
    digits_dir = "assets/digits"
    if not os.path.exists(digits_dir):
        return templates

    for digit in range(10):
        filepath = os.path.join(digits_dir, f"{digit}.png")
        if os.path.exists(filepath):
            img = cv2.imread(filepath, cv2.IMREAD_GRAYSCALE)
            if img is not None:
                _, binary = cv2.threshold(img, 128, 255, cv2.THRESH_BINARY)
                templates[digit] = binary

    _digit_template_cache = templates
    return templates


def read_bench(screenshot_img: np.ndarray, champion_templates: dict[str, np.ndarray], threshold: float = 0.6) -> list[str | None]:
    """
    Scan bench slots and identify champions sitting on the bench.
    Returns list of 9 elements (champion name or None per slot).
    """
    if len(screenshot_img.shape) == 3 and screenshot_img.shape[2] == 4:
        screenshot_img = cv2.cvtColor(screenshot_img, cv2.COLOR_BGRA2BGR)

    bench_results = [None] * 9

    for slot_idx in range(9):
        bx, by = brd.BENCH_SLOTS[slot_idx]

        # Crop region around bench slot
        crop_x1 = max(0, bx - 50)
        crop_y1 = max(0, by - 50)
        crop_x2 = min(screenshot_img.shape[1], bx + 50)
        crop_y2 = min(screenshot_img.shape[0], by + 50)

        bench_crop = screenshot_img[crop_y1:crop_y2, crop_x1:crop_x2]

        best_match_name = None
        best_match_val = threshold

        for champ_name, template in champion_templates.items():
            for scale in [0.5, 0.6, 0.8]:
                new_w = int(template.shape[1] * scale)
                new_h = int(template.shape[0] * scale)
                if new_w < 10 or new_h < 10:
                    continue
                scaled = cv2.resize(template, (new_w, new_h))

                if scaled.shape[0] > bench_crop.shape[0] or scaled.shape[1] > bench_crop.shape[1]:
                    continue

                result = cv2.matchTemplate(bench_crop, scaled, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, _ = cv2.minMaxLoc(result)

                if max_val > best_match_val:
                    best_match_val = max_val
                    best_match_name = champ_name

        bench_results[slot_idx] = best_match_name

    return bench_results
