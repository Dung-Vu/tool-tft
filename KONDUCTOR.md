# KONDUCTOR.md — Hệ Thống Điều Phối AI cho TFT Bot V5

**Phiên bản:** 1.0.0 | **Cập nhật:** 2026-04-19

**Tài liệu:** [`docs/KONDUCTOR_SETUP.md`](docs/KONDUCTOR_SETUP.md) | [`docs/CHECK_IN.md`](docs/CHECK_IN.md)

---

## 🎯 Vai Trò Repo

TFT Bot V5 — Bot tự động hóa bằng computer vision cho Teamfight Tactics (Set 17 Space Gods)

## 📦 Tech Stack

- **Ngôn ngữ:** Python 3.11-3.13
- **Thư viện chính:** OpenCV, NumPy, MSS (chụp màn hình), keyboard (nhập liệu)
- **Vision:** Template matching, OCR cho gold/level/stage/HP
- **Kiến trúc:** Tự động hóa theo phase (phát hiện planning/combat/carousel)
- **Nền tảng:** Windows 10/11, cửa sổ borderless 1920x1080

## 🎮 Sứ Mệnh

Tự động hóa gameplay TFT với:

- Tự động phát hiện phase (planning/combat/carousel)
- Quản lý economy (fast-8, slow-roll, tối ưu interest)
- Kết hợp item và positioning AI
- Hỗ trợ pivot nhiều comp
- Logging analytics (JSONL)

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
- OCR regions: gold, level, stage, timer, HP, carousel

## 📁 Files Quan Trọng

| File               | Mục Đích                                   |
| ------------------ | ------------------------------------------ |
| `main.py`          | Entry point, poll phase, thực thi round    |
| `vision.py`        | Snapshot UI, OCR, phát hiện phase          |
| `game_state.py`    | Game state machine, orchestrator           |
| `strategy.py`      | Economy, items, positioning AI             |
| `config.py`        | Database champions, load comp              |
| `board.py`         | Tọa độ board, UI regions, scale resolution |
| `input_handler.py` | Xử lý nhập chuột/phím                      |
| `calibrate.py`     | Tool calibration cho UI regions            |
| `comps/*.json`     | Cấu hình đội hình                          |

## 🔧 Comp Đang Dùng

Mặc định: `python main.py`
Custom: `python main.py --comp comps\kaisa_fast8.json`

## 🎯 Hotkeys

| Phím    | Tác Vụ                    |
| ------- | ------------------------- |
| `F1`    | Bật AUTO MODE             |
| `F2`    | Bật DEBUG OVERLAY         |
| `F3`    | Dump SNAPSHOT DIAGNOSTICS |
| `F4`    | Bật LCU API               |
| `SPACE` | Manual planning cycle     |
| `ESC`   | Dừng bot                  |

## ⚠️ Guardrails (Ràng Buộc An Toàn)

- **KHÔNG** dùng browser tools khi coding
- **LUÔN** chạy `pytest tests/ -v` sau khi sửa code
- **LUÔN** check `python main.py --diagnose` trước khi deploy
- **KHÔNG BAO GIỜ** sửa tên champion/item mà không cập nhật `config.py`
- **LUÔN** dùng `normalize_champion_name()` khi so sánh champions

## 📊 Trạng Thái Hiện Tại

- **Set:** 17 (Space Gods)
- **Trạng thái:** Sẵn sàng production V5
- **Tính năng:** Phát hiện phase, economy engine, quản lý item, positioning thông minh, multi-comp brain, analytics

---

## 📚 Documentation Tiếng Việt

Tất cả documentation đã được dịch sang tiếng Việt trong folder `docs/`:

- [`docs/KONDUCTOR_SETUP.md`](docs/KONDUCTOR_SETUP.md) — Hướng dẫn sử dụng
- [`docs/CHECK_IN.md`](docs/CHECK_IN.md) — Theo dõi tiến độ
- [`docs/GUARDRAILS.md`](docs/GUARDRAILS.md) — Quy tắc an toàn
- [`docs/CUSTOM_SKILLS.md`](docs/CUSTOM_SKILLS.md) — Custom skills

## 🔗 Ghi Chú Quan Trọng

> **Cách dùng Konductor:** Tag `@KONDUCTOR.md` khi bắt đầu mỗi phiên làm việc với AI.
> Đọc file này + `.konductor/memory/` + `docs/CHECK_IN.md` trước khi code.

> **Lưu ý:** Code và technical terms giữ nguyên tiếng Anh để dễ search và debug.
> Chỉ documentation và comments được dịch sang tiếng Việt.

---
