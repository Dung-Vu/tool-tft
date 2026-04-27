# TFT Bot V5 Big Update Roadmap

## Mục tiêu

V5 chuyển bot từ kiểu `manual SPACE / fixed interval scan` sang kiểu `phase-driven automation`.
Bot giờ poll nhẹ để nhận biết round mới, rồi chỉ chạy logic nặng ở planning phase.

## Status hiện tại

| Upgrade              | Trạng thái              | Đã làm trong code                                                                             |
| -------------------- | ----------------------- | --------------------------------------------------------------------------------------------- |
| Auto Phase Detection | Implemented             | OCR stage/timer/level/HP, detect planning/combat/carousel, auto trigger round execution       |
| Economy Engine       | Implemented             | Interest thresholds, streak tracking, panic mode, fast-8 / slow-roll hooks, XP/reroll budget  |
| Item Management      | Partial but working     | Detect item bench occupancy, recipe recommendation, auto combine if component templates exist |
| Board State Vision   | Implemented (heuristic) | Detect board occupancy, best-effort unit identity, 2⭐/3⭐ estimate, HP/level/stage snapshot  |
| Smart Positioning AI | Implemented             | Default / anti-assassin / anti-shroud / spread modes, auto reposition during planning         |
| Multi-Comp Brain     | Implemented             | Load all comps in `comps/`, score by tier + copies + items, auto pivot support                |
| Analytics & Logging  | Implemented             | JSONL logs for rounds and games in `logs/`                                                    |

## File map

- `main.py`: V5 auto loop, phase polling, round-triggered execution
- `vision.py`: UI snapshot capture, OCR, phase detection, board/item/shop vision
- `game_state.py`: main orchestrator for shop, economy, items, positioning, analytics
- `strategy.py`: economy engine, item manager, positioning AI, multi-comp brain
- `analytics.py`: round/game logs to JSONL
- `bot_types.py`: shared V5 dataclasses and enums
- `board.py`: expanded UI/board/item regions, auto-load overrides from `calibration.json`
- `calibrate.py`: V5 calibration flow for shop, bench, item bench, board, timer, stage, HP
- `capture_items.py`: capture item components into `assets/items/components/`
- `download_items.py`: auto-download 10 base item component icons from CommunityDragon
- `comps/*.json`: multi-comp library for pivot logic

## Những gì bot làm được ngay

1. `F1` bật auto mode.
2. Bot poll phase mỗi `0.35s`.
3. Khi thấy planning round mới, bot sẽ:
    - đọc snapshot UI
    - tính economy plan
    - mua unit theo comp + budget
    - buy XP nếu plan yêu cầu
    - reroll theo budget
    - combine item nếu nhận ra component bench
    - reposition theo mode hiện tại
    - ghi log round vào `logs/tft_rounds.jsonl`
4. `python main.py --diagnose` sẽ chụp 1 snapshot đầy đủ, in report OCR/phase/shop/bench/board/items, lưu diagnostic frame và lưu thêm JSON report chi tiết.
5. `python main.py --calibration-report` sẽ lưu 1 calibration preview frame và in báo cáo field nào đang dùng default.
6. `F3` trong lúc bot đang chạy sẽ dump cả calibration preview lẫn snapshot diagnostics ngay tại thời điểm đó.

## Config schema V5

Trong mỗi file comp JSON, giờ có thể dùng các block sau:

```json
{
    "tier": "A",
    "economy": {
        "strategy": "fast_8",
        "interest_floor": 50,
        "panic_hp": 35,
        "roll_down_to": 20,
        "slow_roll_level": 7
    },
    "positioning": {
        "default_mode": "adaptive",
        "anti_assassin": true,
        "anti_shroud": true
    },
    "item_priority": {
        "CarryName": ["InfinityEdge", "LastWhisper", "GiantSlayer"]
    },
    "carousel_priority": ["BFSword", "RecurveBow", "SparringGloves"]
}
```

## Runtime outputs

- `debug_frames/`: ảnh debug theo round
- `logs/tft_rounds.jsonl`: log từng round
- `logs/tft_games.jsonl`: tổng kết từng game khi bot detect end state
- `calibration.json`: ROI override file, được nạp tự động bởi `board.py`

## Calibration workflow

1. Chạy `python calibrate.py`.
2. Điền lại toàn bộ shop, bench, item bench, board và các OCR region.
3. Restart bot để `board.py` nạp `calibration.json` mới.

`board.py` giờ không cần sửa tay cho mỗi patch UI nữa, trừ khi bạn muốn đổi default hardcoded.
`HP Region` là optional; nếu HUD máu bạn thấy không cố định hoặc không đáng tin, có thể skip và bot sẽ fallback về default / `-1` cho HP.

## Calibration checklist

Những ROI mới trong `board.py` có thể cần tune theo patch UI thực tế:

- `STAGE_REGION`
- `ROUND_TIMER_REGION`
- `HP_REGION`
- `CAROUSEL_CENTER_REGION`
- `ITEM_BENCH_SLOTS`

Nếu OCR stage/timer lệch, ưu tiên chạy lại `calibrate.py` trước. Đây là điểm nhạy nhất của V5.

## Item template workflow

1. Có 3 cách: chụp bằng `python capture_items.py`, tự tải icon component từ web rồi bỏ vào `assets/items/components/`, hoặc chạy `python download_items.py` để bot tự tải từ CommunityDragon.
2. Save đúng tên file như `BFSword`, `RecurveBow`, `NeedlesslyLargeRod`, `Tear`, `ChainVest`, `NegatronCloak`, `GiantsBelt`, `SparringGloves`.
3. Template sẽ được bot load tự động từ `assets/items/components/`.
4. PNG có nền trong suốt tải từ web cũng dùng được; loader sẽ tự crop alpha trước khi match.
5. Item matcher đã có nhánh riêng cho icon web: nó combine grayscale + edge score để chịu background trong game tốt hơn.

Thư mục này đã có sẵn file hướng dẫn để giữ naming consistent với recipe engine.
Startup cũng sẽ báo chính xác template component nào còn thiếu.
`capture_items.py --report` cũng sẽ ghi `manifest.json` để bạn xem coverage hiện tại.

## Multi-comp library hiện tại

- `custom_comp.json`: custom shell mặc định
- `kog_slow_roll.json`: slow-roll 1-cost opening
- `kaisa_fast8.json`: AD fast-8 opener
- `seraphine_ap_flex.json`: AP fast-8 opener
- `vayne_reroll.json`: level-7 AD reroll line
- `missfortune_fast9.json`: AD capped fast-9 line
- `xerath_legendary_cap.json`: AP capped fast-9 line

## Gợi ý nâng tiếp

1. Chụp thêm item component templates vào `assets/items/components/` để item combine chính xác hơn.
2. Tạo thêm nhiều file comp trong `comps/` để multi-comp brain có dữ liệu pivot thực.
3. Calibrate lại board/item regions bằng screenshot mới của patch hiện tại.
4. Nếu muốn scout opponent thật, thêm vision cho bảng opponent bên phải và feed vào `PositioningAI`.

## Ghi chú kỹ thuật

- Champion names giờ được normalize tự động, nên các mismatch kiểu `Kog'Maw` / `KogMaw` không còn làm bot bỏ mua unit.
- Board/star detection hiện là heuristic. Nó đủ để drive automation nhưng chưa phải ground-truth computer vision.
- Auto phase detection ưu tiên `stage + timer`; khi OCR timer fail, bot fallback sang heuristic planning detection thay vì dừng cứng.
- Multi-comp item scoring giờ map desired full items -> required components, nên opening items trên bench đã có thể tác động trực tiếp tới pivot score.
