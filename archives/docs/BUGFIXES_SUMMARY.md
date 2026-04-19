# Bug Fixes Summary - TFT Bot V5

Date: 2026-04-16

## Overview
Đây là summary của tất cả các bugs đã fix và cải tiến đã thực hiện cho TFT Bot V5.

---

## 🐛 Critical Bugs Fixed

### 1. Input Union Race Condition (input_handler.py)
**Vấn đề:** Các structures `InputUnion` không được initialize trước khi access, gây undefined behavior và có thể crash.

**Fix:** Thêm initialization rõ ràng cho `MouseInput()` và `KeybdInput()` trước khi set fields:
```python
inp = Input()
inp.type = INPUT_MOUSE
inp.union.mi = MouseInput()  # Initialize union first
inp.union.mi.dx = abs_x
```

**Files changed:** input_handler.py (6 locations)

### 2. Screenshot Capture Error Handling (main.py)
**Vấn đề:** Không handle exception khi `sct.grab()` fail (monitor disconnect, switch display).

**Fix:** Thêm try-catch blocks với fallback về primary monitor:
```python
try:
    screenshot = np.array(sct.grab(active_region))
except Exception as e:
    logger.error(f"  Screenshot capture failed: {e}")
    active_region = dict(sct.monitors[1])  # Fallback
    screenshot = np.array(sct.grab(active_region))
```

**Files changed:** main.py (3 locations)

---

## 🔴 High Priority Bugs Fixed

### 3. Comp JSON Validation (config.py)
**Vấn đề:** `load_comp()` chỉ validate 3 required fields, không check validity của:
- Board positions (row/col range)
- Level targets (stage format, level range)
- Item priority (item names tồn tại)

**Fix:** Thêm 3 validation functions:
- `_validate_board_positions()` - check row 0-3, col 0-6
- `_validate_level_targets()` - check stage_X format, level 1-10
- `_validate_item_priority()` - check items exist in ITEM_RECIPES/ITEM_COMPONENTS

**Files changed:** config.py

### 4. Reroll Logic Bug (strategy.py)
**Vấn đề:** Khi `reroll_target_level = 0` (default), điều kiện reroll luôn False dù `slow_roll_level` có giá trị.

**Fix:** Thêm fallback condition:
```python
elif reroll_target_level == 0 and slow_roll_level > 0 and snapshot.level == slow_roll_level and gold > reroll_floor:
    reroll_budget = gold - reroll_floor
```

**Files changed:** strategy.py

---

## 🟠 Medium Priority Bugs Fixed

### 5. Action Log Not Cleared Between Games (game_state.py)
**Vấn đề:** Action log không được clear khi game end, gây nhầm lẫn data giữa các games.

**Fix:** Thêm `inp.clear_action_log()` trong `report_game_end()`:
```python
def report_game_end(self, result: str, placement: int | None = None) -> None:
    if self.analytics:
        self.analytics.record_game_end(...)
    if inp.is_dry_run():
        inp.clear_action_log()
```

**Files changed:** game_state.py

### 6. Vision Thresholds Hardcoded (vision.py)
**Vấn đề:** Thresholds hardcoded khắp nơi, khó adjust cho môi trường khác nhau.

**Fix:** Đưa tất cả thresholds vào constants ở đầu file:
```python
THRESHOLD_CHAMPION_MATCH = 0.65
THRESHOLD_ITEM_MATCH = 0.46
THRESHOLD_DIGIT_MATCH = 0.36
THRESHOLD_ACCEPT_BUTTON = 0.8
MIN_REGION_VARIANCE = 320.0
BOARD_MIN_VARIANCE = 620.0
CAROUSEL_MIN_BRIGHTNESS = 85
# ... etc
```

**Files changed:** vision.py (10+ locations)

---

## 🟡 Improvements Added

### 7. Logging Module Integration (main.py, game_state.py)
**Vấn đề:** Dùng `print()` khắp nơi, khó filter/debug/redirect logs.

**Fix:** 
- Thêm `logging` module với config:
  - Log level: INFO
  - Format: `%(asctime)s [%(levelname)s] %(message)s`
  - Handlers: FileHandler (logs/tft_bot.log) + StreamHandler
- Replace tất cả `print()` bằng `logger.info()/warning()/error()`

**Files changed:** main.py, game_state.py

### 8. Digit Template Cache Documentation (vision.py)
**Vấn đề:** Comment không rõ về cache memory footprint.

**Fix:** Thêm comment giải thích cache chỉ có 3 groups cố định:
```python
# Cache for digit templates (0-9) grouped by size variant.
# Only 3 groups exist: "default", "large", "small" - fixed memory footprint.
_digit_template_cache: dict[str, dict[int, np.ndarray]] = {}
```

**Files changed:** vision.py

---

## 📋 Files Modified

| File | Changes |
|------|---------|
| `input_handler.py` | Fixed Input Union initialization (6 locations) |
| `main.py` | Added logging, error handling for screenshots |
| `game_state.py` | Added logging, clear action log on game end |
| `config.py` | Added comp JSON validation functions |
| `strategy.py` | Fixed reroll logic bug |
| `vision.py` | Made thresholds configurable, documented cache |

---

## ✅ Testing Recommendations

1. **Input Union fix:** Test bot trong 1-2 games, monitor cho crashes
2. **Screenshot error handling:** Thử switch monitor trong khi bot running
3. **Comp validation:** Test với comp JSON có lỗi (invalid positions, unknown items)
4. **Reroll logic:** Test slow_roll comp ở level 7
5. **Logging:** Check logs/tft_bot.log sau khi chạy

---

## 📝 Additional Notes

- Tất cả changes backward compatible với existing configs
- Logging có thể điều chỉnh level trong main.py
- Vision thresholds có thể tune trong vision.py nếu need adjustment

---

*Made by Claude Code - TFT Bot V5 Bug Fix Sprint*
