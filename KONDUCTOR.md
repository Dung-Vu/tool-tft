# KONDUCTOR.md — Hệ Thống Điều Phối AI cho TFT Bot V5 Core

**Phiên bản:** 2.0.0 | **Cập nhật:** 2026-04-19

---

## 🎯 Vai Trò Repo

TFT Bot V5 Core — Bot tự động hóa bằng computer vision cho Teamfight Tactics (Set 17 Space Gods)

**Tập trung vào core features:**

- Auto mua tướng (manual buy list)
- Roll/reroll shop
- Xắp xếp đội hình (positioning)

## 📦 Tech Stack

- **Ngôn ngữ:** Python 3.11-3.13
- **Thư viện chính:** OpenCV, NumPy, MSS (chụp màn hình), keyboard (nhập liệu), EasyOCR
- **Vision:** Template matching, OCR cho shop detection
- **Kiến trúc:** Tự động hóa theo phase (phát hiện planning/combat/carousel)
- **Nền tảng:** Windows 10/11, cửa sổ borderless 1920x1080

## 🎮 Sứ Mệnh

Tự động hóa gameplay TFT với:

- Tự động phát hiện phase (planning/combat/carousel)
- **MANUAL BUY MODE** — Chỉ mua theo danh sách user config (buy_rules.json)
- Roll/reroll shop theo budget
- Xắp xếp đội hình (adaptive, anti-assassin, auto-positioning optional)
- **FAST MODE** — Bỏ positioning để tăng tốc độ scan + buy

## 📋 Quy Tắc Cốt Lõi

### Nhập/Xuất

- Dùng `SendInput` cho chuột/phím giống người thật (không phải pyautogui)
- Random delays giữa các action (chống phát hiện)
- Không inject memory hay DLL hooks
- Chỉ dùng vision detection (không sửa file game)

### Phong Cách Code

- 4-space indentation, type hints khi có thể
- `snake_case` cho functions/modules, `UPPER_SNAKE_CASE` cho constants
- Mỗi module định nghĩa `__all__` cho public API
- Conventional commits: `feat:`, `fix:`, `chore:`

### Ràng Buộc Game

- TFT phải chạy ở 1920x1080 borderless windowed
- Cần calibration cho resolution custom
- Shop detection: OCR-first với template fallback

## 📁 Files Quan Trọng (Core Version)

| File               | Mục Đích                                   |
| ------------------ | ------------------------------------------ |
| `main.py`          | Entry point, phase polling,极简 logging    |
| `vision_core.py`   | Snapshot UI, shop scan (buy_targets only)  |
| `game_state.py`    | Game state machine, orchestrator           |
| `strategy.py`      | Economy, items, positioning AI             |
| `config.py`        | Champion DB, load comp, buy_rules resolver |
| `board.py`         | Tọa độ board, UI regions, scale resolution |
| `input_handler.py` | Xử lý nhập chuột/phím (SendInput)          |
| `bot_types.py`     | Data types (dataclasses)                   |
| `launcher_ui.py`   | UI điều khiển (compact, manual buy list)   |

## 📁 Files Archived (không dùng core)

Located in `archives/` folder:

- `LCU_integration/` — LCU API, data fusion
- `analytics_debug/` — Analytics logging, overlay
- `calibration_tools/` — Calibration/capture scripts
- `download_tools/` — Template download scripts
- `setup_validation/` — Setup wizard, runtime validation
- `test_scripts/` — Adhoc test files
- `vision_v2/` — Experimental OCR-first vision
- `docs/` — Archived documentation

## 🔧 Comp Đang Dùng

Mặc định: `python main.py`
Custom: `python main.py --comp comps\kaisa_fast8.json`

**Manual Buy Mode:**

- Bot load `comps/buy_rules.json` (mode=replace)
- Chỉ mua champions trong danh sách
- Ignore comp champions

## 🎯 Hotkeys (Core Version)

| Phím    | Tác Vụ                |
| ------- | --------------------- |
| `F1`    | Bật AUTO MODE         |
| `SPACE` | Manual planning cycle |
| `R`     | Reroll shop           |
| `F`     | Buy XP                |
| `ESC`   | Dừng bot              |

## ⚠️ Guardrails (Ràng Buộc An Toàn)

- **KHÔNG** dùng browser tools khi coding
- **LUÔN** chạy `pytest tests/ -v` sau khi sửa code
- **KHÔNG BAO GIỜ** sửa tên champion/item mà không cập nhật `config.py`
- **LUÔN** dùng `normalize_champion_name()` khi so sánh champions
- **LUÔN** dùng `get_scale_factor()` cho tọa độ (không hardcode)

## 📊 Trạng Thái Hiện Tại

- **Set:** 17 (Space Gods)
- **Trạng thái:** Core v2.0 — Manual Buy Mode + Minimal Logging
- **Tính năng:** Manual buy, roll, positioning (optional), economy
- **Speed:** ~100-150ms/round (no positioning), ~200ms (with positioning)
- **Tests:** 49 passed

---

## 📚 Documentation Tiếng Việt

- [`docs/CHECK_IN.md`](docs/CHECK_IN.md) — Theo dõi tiến độ
- [`docs/GUARDRAILS.md`](docs/GUARDRAILS.md) — Quy tắc an toàn
- [`docs/CUSTOM_SKILLS.md`](docs/CUSTOM_SKILLS.md) — Custom skills

## 🔗 Ghi Chú Quan Trọng

> **Cách dùng Konductor:** Tag `@KONDUCTOR.md` khi bắt đầu mỗi phiên làm việc với AI.
> Đọc file này + `.konductor/memory/` + `docs/CHECK_IN.md` trước khi code.

> **Lưu ý:** Code và technical terms giữ nguyên tiếng Anh để dễ search và debug.
> Chỉ documentation và comments được dịch sang tiếng Việt.

---

## 🚀 Performance Optimizations (2026-04-19)

### Speed Improvements

| Optimization                            | Before                   | After                | Improvement          |
| --------------------------------------- | ------------------------ | -------------------- | -------------------- |
| Pre-filter templates (buy_targets only) | 65 templates             | ~10 templates        | **6.5x faster**      |
| Reduce template scales                  | 3 scales (1.0, 0.8, 0.6) | 2 scales (1.0, 0.9)  | **1.5x faster**      |
| Remove OCR (gold/level/stage/timer/hp)  | 5 OCR regions            | 0 OCR regions        | **~150-200ms saved** |
| Remove item bench scan                  | 10 slots scan            | Skipped              | **~50-100ms saved**  |
| Remove board scan (--no-positioning)    | 28 hexes scan            | Skipped              | **~50-100ms saved**  |
| Reduce delays                           | 0.25-0.45s               | 0.08-0.20s           | **2-3x faster**      |
| **Total**                               | ~450ms/round             | **~100-150ms/round** | **~3-4x faster!**    |

### Code Cleanup

- Removed: Comp dropdown, Mode dropdown from UI
- Removed: Accept button detection
- Removed: Verbose logging (startup + in-game)
- Simplified: UI layout (compact, ~370 lines)
- Simplified: Log output (~10 lines startup, ~2 lines in-game)

### Manual Buy Mode

- Default: `mode=replace` (ignore comp, only buy from list)
- UI: Checkbox for Auto Positioning (disable for max speed)
- Config: `comps/buy_rules.json` với danh sách champions

---
