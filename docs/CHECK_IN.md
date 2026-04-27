# CHECK_IN.md — Theo Dõi Tiến Độ Phiên Làm Việc

**Phiên Hiện Tại:** 2026-04-24

---

## 🎯 Task Hiện Tại

✅ **Konductor Update — HOÀN THÀNH**

## ✅ Đã Hoàn Thành (Session 2026-04-19)

### Archive Non-Core Files

- [x] Create archive folder structure (`archives/`)
- [x] Move LCU integration files → `archives/LCU_integration/`
- [x] Move analytics/debug files → `archives/analytics_debug/`
- [x] Move calibration/capture tools → `archives/calibration_tools/`
- [x] Move download scripts → `archives/download_tools/`
- [x] Move setup/validation → `archives/setup_validation/`
- [x] Move adhoc test scripts → `archives/test_scripts/`
- [x] Move vision_v2 → `archives/vision_v2/`
- [x] Move non-essential docs → `archives/docs/`
- [x] Update `main.py` — remove archived imports
- [x] Update `game_state.py` — remove archived imports
- [x] Fix test — replace Xerath (Set 16) → Bard (Set 17)
- [x] Move `test_regressions.py` → archive (depends on LCU)
- [x] All 37 tests passing

### Setup Konductor Workflow (Earlier Session)

- [x] Nghiên cứu package konductor-workflow
- [x] Tạo cấu trúc folder (`.konductor/memory/`, `docs/`)
- [x] Tạo `KONDUCTOR.md` — file contract chính
- [x] Tạo `KONDUCTOR_MEMORY.md` — constraints & anti-patterns
- [x] Tạo `KONDUCTOR_VISION_ROADMAP.md` — vision & goals
- [x] Tạo `KONDUCTOR_ADR_HISTORY.md` — architecture decisions
- [x] Tạo `docs/CHECK_IN.md` — file này
- [x] Tạo `docs/CUSTOM_SKILLS.md` — custom skills
- [x] Tạo `docs/GUARDRAILS.md` — guardrails
- [x] Dịch documentation sang tiếng Việt

## 🚧 Đang Làm

Không có — Konductor đã cập nhật theo runtime hiện tại.

## 📝 Bước Tiếp Theo

1. Test bot với game thực tế sau runtime optimization pass
2. Theo dõi log `Buy targets reloaded`, `BOUGHT`, và `[PERF]` khi chơi thật
3. Fine-tune OCR/name coords nếu shop thực tế còn miss target
4. Thêm champion templates nếu thiếu

## 🧠 Ghi Chú Session

### Archive Changes

- **Files archived:** 30+ files moved to `archives/`
- **Core files remaining:** 11 Python modules
- **Tests:** 37 passed (all green)
- **Simplified:** Removed LCU, analytics, overlay, calibration tools

### Project Now Focuses On

- Auto mua tướng theo comp config
- Roll/reroll shop theo economy budget
- Positioning AI (adaptive, anti-assassin, anti-shroud)
- Item combination khi có components
- Economy management (fast-8, slow-roll, panic mode)

## 📖 Lịch Sử Sessions

### Session 2026-04-19 (Archive)

- **Làm gì:** Archive non-core files, simplify project
- **Kết quả:** 30+ files archived, 11 core modules remaining
- **Bài học:** Focus = better maintainability
- **Next:** Test with real gameplay

### Session 2026-04-19 (Buy/Roll/Positioning Polish)

- Lam gi: harden game_state cho auto buy, reroll, va sap xep doi hinh
- Ket qua: them logic bench capacity + board capacity checks, carry roll-stop target, swap reposition
- Tests: 42 passed (`pytest tests/ -v`)
- Next: test in-game voi `python main.py --dry-run` va sat behavior trong planning phase

### Session 2026-04-19 (Dynamic Buy Rules)

- Lam gi: tach buy logic khoi comp, ho tro buy-rules JSON + hot-reload
- Ket qua: them `--buy-rules`, them `config.load_buy_rules()` + `config.resolve_buy_targets()`
- Notes: co file mau `comps/buy_rules.example.json`
- Tests: 46 passed (`pytest tests/ -v`)

### Session 2026-04-19 (One-Command Run)

- Lam gi: toi gian hoa khoi dong de chi can `python main.py`
- Ket qua: auto nap `comps/buy_rules.json` mac dinh, khong can truyen them flag
- Notes: co the tat buy-rules bang `--buy-rules off`
- Tests: 46 passed (`pytest tests/ -v`)

### Session 2026-04-19 (Desktop UI Launcher)

- Lam gi: them UI desktop de thao tac bot de hon
- Ket qua: them `launcher_ui.py` (chon comp, sua buy-rules, start/stop bot, xem log realtime)
- Notes: UI luu truc tiep vao `comps/buy_rules.json` de bot hot-reload
- Tests: 46 passed (`pytest tests/ -v`)

### Session 2026-04-19 (UI Viet Hoa + Xoa Auto-Buy)

- Lam gi: doi UI sang tieng Viet, bo sung thao tac xoa tuong khoi auto-buy ro rang
- Ket qua: co danh sach `auto-buy` rieng + nut `Them`, `Xoa`, `Xoa het`, `Uu tien len/xuong`
- Notes: hanh vi xoa khong can chinh tay JSON nua
- Tests: 46 passed (`pytest tests/ -v`)

### Session 2026-04-19 (Auto-Start for Auto Buy)

- Lam gi: bo sung `--auto-start` de bot tu bat AUTO MODE khi khoi dong
- Ket qua: start tu UI se auto ON, khong can bam F1 nua
- Notes: UI default doi sang LIVE (`dry-run` mac dinh tat)
- Tests: 46 passed (`pytest tests/ -v`)

### Session 2026-04-19 (Anti False-Phase Stability)

- Lam gi: chan false detect phase khi khong nhan dien cua so TFT, siet dieu kien tao new round
- Ket qua: giam carousel/idle dao phase ao, ngan bot chay mua/roll tren snapshot rac
- Notes: UI start se tu iconify, can dua cua so TFT len foreground de bot hoat dong
- Tests: 48 passed (`pytest tests/ -v`)

### Session 2026-04-19 (Shop OCR Fallback + Detection Tuning)

- Lam gi: bo phu thuoc `name_coords` cho OCR shop, them fallback crop theo `SHOP_SLOTS`
- Ket qua: tăng kha nang doc shop khi thieu file calibration OCR, giam false carousel do shop-visible
- Notes: nap champion templates full + warning neu thieu template cua comp
- Tests: 48 passed (`pytest tests/ -v`)

### Session 2026-04-19 (Align With test_shop_buy Working Path)

- Lam gi: them mode `shop-ocr-only` + `full-monitor-capture` cho main flow
- Ket qua: main bot co the chay cung duong detect shop nhu `test_shop_buy.py --ocr-only`
- Notes: UI them toggle `Shop OCR-only` va `Capture full monitor`
- Tests: 48 passed (`pytest tests/ -v`)

### Session 2026-04-19 (Planning Trigger Fallback)

- Lam gi: cho phep trigger round khi transition vao planning du OCR stage/timer fail
- Ket qua: bot van chay mua/roll mot lan moi lan vao planning, khong bi spam lap trong cung planning
- Notes: giam log spam do round_key ao khi OCR yeu
- Tests: 49 passed (`pytest tests/ -v`)

### Session 2026-04-19 (Shop OCR Multi-Region Recovery)

- Lam gi: harden OCR shop de khong phu thuoc duy nhat vao `name_coords.py`
- Ket qua: them OCR multi-region per slot + fuzzy normalize ten tuong + fallback template khi OCR-only ra toan `None`
- Notes: fix case log `Shop scan: no matches` du shop hien thi
- Tests: 49 passed (`pytest tests/ -v`)

### Session 2026-04-19 (Apply User Name Coordinates)

- Lam gi: ap dung toa do OCR name theo tung slot user cung cap
- Ket qua: them `name_coords.py` tai repo root + ho tro `NAME_SLOT_REGIONS` trong `vision_core.py`
- Notes: loader uu tien path theo module dir de khong phu thuoc CWD khi chay tu UI
- Tests: pending

### Session 2026-04-19 (Opportunistic Buy When Gold OCR Fails)

- Lam gi: bo sung fallback mua tuong khi OCR vang fail (`gold=-1`)
- Ket qua: neu shop da detect va champ nam trong `buy_targets`, bot van click mua du economy OCR khong co du lieu
- Notes: khong mo rong buy XP/reroll trong mode nay de tranh hanh vi hung hang
- Tests: pending

### Session 2026-04-19 (Buy Target Diagnostics)

- Lam gi: them log chan doan buy-target tai startup va trong moi vong shop
- Ket qua: log ro rang khi shop khong co tuong thuoc danh sach mua
- Notes: giam nham lan bot khong mua do OCR voi bot khong mua do target filter
- Tests: pending

### Session 2026-04-19 (UI Auto-Buy Mode Safety)

- Lam gi: giam nham lan `mode=comp` khien danh sach auto-buy bi bo qua
- Ket qua: them tuong tu UI se tu doi mode sang `merge`; log canh bao ro nghia mode khi save/start
- Notes: huong dan user chuyen `merge/replace` neu muon mua theo danh sach custom
- Tests: pending

### Session 2026-04-19 (UI Simplify + Bigger Log)

- Lam gi: thiet ke lai `launcher_ui.py` theo huong toi gian, de thao tac nhanh
- Ket qua: bo controls nang cao thua, giu luong chinh (chon comp, mode, auto-buy, start/stop)
- Ket qua: log frame lon hon, font lon hon (`Consolas 12`), them nut `Xoa log` + horizontal scroll
- Notes: command start UI gioi han vao path de mac dinh on dinh (`--auto-start`, tuy chon `--dry-run`)
- Tests: pending

### Session 2026-04-19 (Safer Opportunistic Buy + OCR Filter)

- Lam gi: giam false-buy khi OCR ten/cost khong chac chan
- Ket qua: opportunistic mode chi mua khi slot cost detect duoc va khop expected cost champion
- Ket qua: tang nguong OCR champion + siet fuzzy matching cutoff
- Ket qua: UI save buy-rules tu dong doi sang `replace` neu user dang dung danh sach custom
- Tests: pending

### Session 2026-04-19 (Realtime Shop Tick)

- Lam gi: bo sung scan/mua shop lien tuc trong planning thay vi cho round trigger duy nhat
- Ket qua: them `run_realtime_shop_tick()` trong `GameStateMachine`
- Ket qua: `main.py` them realtime polling moi `1.2s` voi snapshot lightweight (skip board/items)
- Ket qua: toi uu OCR shop giam so lan `readtext` moi slot
- Tests: pending

### Session 2026-04-19 (Faster Realtime Tick)

- Lam gi: giam `REALTIME_SHOP_TICK_INTERVAL` tu `1.2s` xuong `0.8s`
- Ket qua: bot scan/mua shop nhanh hon trong planning
- Notes: tang responsiveness, doi lai CPU load cao hon nhe
- Tests: pending

### Session 2026-04-19 (Konductor Setup)

- **Làm gì:** Nghiên cứu và cài đặt Konductor Workflow
- **Kết quả:** 10 files tạo mới
- **Bài học:** Konductor là hệ thống documentation, không automation

### Session 2026-04-19 (Core Dead Code Cleanup)

- Lam gi: doi chieu audit AI voi source/test de xoa dead code thuc su
- Ket qua: bo `ItemManager`, `MultiCompBrain`, `ItemRecommendation`, cac field/method khong co caller
- Ket qua: giu `run_realtime_shop_tick()`, `EconomyPlan`, `PositioningPlan` vi van duoc dung trong flow hien tai
- Notes: bo sung `json` import thieu trong `main.py` cho nhanh buy-rules reload failure path
- Tests: 37 passed (`pytest tests/ -v`)

### Session 2026-04-22 (Buy-Target Shop Detection Fix)

- Lam gi: sua `vision_core.py` de buy-target path khong bo qua OCR khi co `ocr_reader`
- Ket qua: shop snapshot cho buy-targets uu tien OCR theo danh sach mua, roi fallback template khi can
- Ket qua: matcher template tu dong them fit-scale khi template lon hon crop shop
- Notes: root cause cua log `Buy skipped: shop empty` la fast path chi dung template trong khi template 120x120 khong fit crop 100x140 va OCR dang bi bo qua
- Tests: 49 passed (`pytest tests/ -v`)

### Session 2026-04-22 (Round-Start Capture Trim)

- Lam gi: bo full snapshot du thua o dau round trong `main.py`
- Ket qua: round-start va hotkey `SPACE` dung `core` snapshot, sau do de `play_round()` tu chup `shop/full` dung theo nhu cau
- Notes: tranh `capture_full` som chi de bi shop/full recapture de len ngay sau do; dac biet giam chi phi khi `positioning=False`
- Tests: 49 passed (`pytest tests/ -v`)

### Session 2026-04-22 (Compact Shop OCR Strip)

- Lam gi: toi uu `vision_core.py` de OCR shop gom 5 ten vao mot strip ngan thay vi scan nhieu vung OCR rieng le
- Ket qua: khi buy-target dang co mat trong shop, `read_shop` tren frame that giam tu ~891ms xuong ~526ms trong benchmark repo
- Notes: click/input khong phai nut that co chai; `buy_from_shop` van chi ~45-50ms, do tre chu yeu nam o EasyOCR shop scan
- Tests: 50 passed (`pytest tests/ -v`)

### Session 2026-04-22 (Auto-Buy Fast Path Options 1+2)

- Lam gi: cat slow per-slot OCR fallback trong buy-target speed path va them small-target template shortcut cho danh sach 1-3 tuong
- Ket qua: case target khong co trong shop giam tu ~3324ms xuong ~477ms tren benchmark repo (`Aatrox`, `Caitlyn` absent)
- Ket qua: them fast template shortcut + tests de bo qua OCR neu template cua 1-3 target da du chac chan
- Notes: full benefit cua option 2 phu thuoc do hop cua portrait template va detect cost voi tung target thuc te
- Tests: 52 passed (`pytest tests/ -v`)

### Session 2026-04-22 (Realtime Duplicate-Buy Debounce)

- Lam gi: them cooldown ngan theo `slot + champion + cost` trong `game_state.py` de chan bot click lai cung shop slot khi UI chua kip update sau lan mua truoc
- Ket qua: fix case log mua lap `Leona` / `Ezreal` tren cac realtime tick lien tiep mac du do chi la cung mot slot chua refresh xong
- Notes: debounce hien tai la 1.0s; van cho phep retry lai sau cooldown neu click truoc do that bai hoac unit van con tren shop
- Tests: 54 passed (`pytest tests/ -v`)

### Session 2026-04-24 (Codex Sub-Agent Standing Authorization)

- Lam gi: cap nhat `AGENTS.md` de Codex duoc chu dong dung sub-agents khong can xin phep tung lan
- Ket qua: them standing authorization cho `explorer` va `worker` tren moi file/module/folder theo scope task
- Notes: parent agent van chiu trach nhiem plan, integration, review cuoi va tests; sub-agent van phai theo repo guardrails
- Notes: KRouter profile main model = `gpt-5.5` voi `model_reasoning_effort = "high"`; sub-agent policy = `gpt-5.3-codex` high reasoning
- Tests: 55 passed (`.venv\Scripts\python.exe -m pytest tests/ -v`); con warning `.pytest_cache` bi deny quyen ghi cache

---

**Cập nhật cuối:** 2026-04-24
**Trạng thái:** ✅ Core Version Ready

### Session 2026-04-24 (Balanced Auto-Buy Fast Path)

- Lam gi: them `ShopSlotVision` metadata, `shop_signature`, template-first fast path 8 target theo `buy_priority`, va OCR fallback async/cache.
- Ket qua: `read_shop_details()` giu `read_shop()` tuong thich, auto-buy chi click khi target/cost/source/confidence hop le.
- Ket qua: debounce mua dung `shop_signature + slot + champion + cost`, tu clear khi shop frame doi de khong skip sau reroll nhanh.
- Tool: them `tools/benchmark_shop_scan.py` de capture/benchmark shop frame that va in score/source/confidence.
- Tests: 77 passed (`.venv\Scripts\python.exe -m pytest tests/ -v`).

### Session 2026-04-19 (Comment Log + Dead API Cleanup)

- Lam gi: tiep tuc don comment/log thua va quet dead code toan repo
- Ket qua: gon `main.py`, `launcher_ui.py`, bo `discover_comp_files` khoi `__all__`, bo `GameStateMachine.get_status()`
- Ket qua: rut gon `input_handler.py` ve public API core dang duoc dung; bo session limiter va mouse helpers khong co caller
- Ket qua: don signature thua (`EconomyEngine.build_plan`, `capture_snapshot`, `GameStateMachine.__init__`)
- Tests: 37 passed (`pytest tests/ -v`)

### Session 2026-04-19 (Config Vision API Cleanup)

- Lam gi: tiep tuc don comment/noise trong `config.py`, `vision_core.py` va audit package export
- Ket qua: bo tham so helper thua trong `config.py`, bo `use_cache` thua trong `capture_core_snapshot()`
- Ket qua: don docstring/comment cu trong `vision_core.py`, bo alias export du `ACCEPT_BUTTON_THRESHOLD` trong `vision/__init__.py`
- Tests: 37 passed (`pytest tests/ -v`)

### Session 2026-04-19 (Logging + Vision API Polish)

- Lam gi: tiep tuc don comment/log noise va audit public API trong core modules
- Ket qua: chuyen print noi bo sang logging o oard.py, config.py, ision_core.py`r
- Ket qua: gon ision/**init**.py ve compatibility layer sach hon, dung relative submodule import
- Ket qua: bo cac marker comment # Module public API con lai trong core packages
- Notes: giu input_handler.py dry-run print va giu vision compatibility surface de tranh regression
- Tests: 37 passed (pytest tests/ -v)

### Session 2026-04-24 (Runtime Auto-Buy Retargeting)

- Lam gi: lam UI doi danh sach auto-buy nhanh hon khi bot dang chay
- Ket qua: them o `Nhap nhanh`, search champion, double-click/Enter de them, Delete de xoa, va auto-save sau moi thay doi
- Ket qua: `main.py` hot-reload buy-rules bang file signature va log `Buy targets reloaded` khi target moi duoc ap dung
- Tests: 58 passed (`.venv\Scripts\python.exe -m pytest tests/ -v`)

### Session 2026-04-24 (Repo-Wide Bug Review)

- Lam gi: ra soat source core theo luong runtime va fix bug logic phat hien duoc
- Fix: `--dry-run` trong `main.py` gio thuc su bat dry-run input mode, tranh gui input that khi test
- Fix: shop-only capture region tra `frame_origin` dung voi crop origin, giam sai lech khi dung capture window/monitor offset
- Fix: `config.normalize_champion_name()` canonicalize case-insensitive; `buy_rules` thieu mode mac dinh ve `replace`
- Fix: remove stale `vision.regions.get_item_bench_region()` vi item feature da xoa va constant board khong con ton tai
- Fix: normalize carry name trong positioning, them staticmethod thieu trong `GameStateMachine`
- Tests: 66 passed (`.venv\Scripts\python.exe -m pytest tests/ -v`); compileall passed

### Session 2026-04-24 (Runtime Optimization Pass)

- Lam gi: tiep tuc soi performance/runtime ergonomics sau bug review
- Optimize: EasyOCR load trong background bang `OCRReaderProvider`, bot startup nhanh hon va dung template fallback toi khi OCR ready
- Optimize: cache shop-name OCR regions de khong import `name_coords.py` lai moi realtime tick
- Optimize: throttle log shop scan trong `GameStateMachine`, giam spam log khi shop khong doi nhung van log khi mua/cham
- Fix nho: UI auto-save khong hoi confirm rong lan hai sau thao tac xoa danh sach
- Tests: 70 passed (`.venv\Scripts\python.exe -m pytest tests/ -v`); compileall passed

### Session 2026-04-24 (Konductor Refresh)

- Lam gi: update Konductor docs/memory theo runtime hien tai sau bug review + optimization pass
- Ket qua: `KONDUCTOR.md` cap nhat v3.1.0, tests=70, flow realtime shop tick, EasyOCR background, hot-reload buy-rules
- Ket qua: `.konductor/memory/` bo noi dung stale ve economy/items trong core, them lessons ve dry-run/capture origin/log throttle
- Ket qua: `docs/CHECK_IN.md` top section cap nhat phien hien tai va next steps thuc te
- Tests: 70 passed (`.venv\Scripts\python.exe -m pytest tests/ -q`); compileall passed

### Session 2026-04-19 (Shop Scan + Auto-Buy Speed Upgrade)

- Lam gi: tach shop-only capture path va toi uu scan/mua shop theo buy_targets
- Ket qua: them capture_shop_snapshot() va doi game loop sang 3 muc capture core/shop/full
- Ket qua: them cache cho filtered/scaled templates, OCR dung strong-hit early stop, chi detect cost cho slot da nhan dien
- Ket qua: auto-buy giu guard an toan: skip khi khong du gold hoac slot cost lech config cost
- Ket qua: them test cho shop capture, cost filtering, va final full capture chi khi can positioning
- Tests: 43 passed (pytest tests/ -v)

### Session 2026-04-20 (Fast Buy Relaxed Guards + Perf Timing)

- Lam gi: bo verify cost check va bo gate bench/board space trong auto-buy theo yeu cau
- Ket qua: bot chi can uy_targets khop va du gold la se click mua; van giu cap copies va target filter
- Ket qua: them slow-path perf log cho capture\_\*,
  ead_shop, va uy_from_shop`r
- Ket qua: giam REALTIME_SHOP_TICK_INTERVAL tu .8s xuong .6s de mua nhanh hon trong planning
- Ket qua: don them docstring/noise nho o launcher_ui.py`r
- Tests: 43 passed (pytest tests/ -v)

### Session 2026-04-24 (Realtime Diagnostic Fix Pass)

- Lam gi: fix calibration preview crash sau khi item bench bi xoa, tang OCR fallback cho shop target partial hit, tach realtime shop scheduler khoi phase poll, va them warning khi resolution khong phai 1920x1080 ma chua calibration.
- Ket qua: `capture_shop_snapshot()` co lightweight phase reuse de khong doc stage/timer tren shop crop khi previous snapshot con fresh.
- Follow-up runtime log: `shop empty` trong target-only scan duoc doi thanh `no buy target detected`, va `capture_core_snapshot()` reuse stage/timer khi planning snapshot con fresh de giam OCR phase lap lai.
- Follow-up benchmark: live OCR doc duoc `Aatrox` nhung cost detector tra 0; buy path gio chi infer config cost khi OCR target confidence >= 0.90.
- Follow-up live: `Caitlyn` mua duoc, nhung `Aatrox` co luc strip OCR miss; sua bug slot fallback bi skip va bat per-slot OCR fallback cho target scan.
- Follow-up live 2: target-template miss toan bo thi `read_shop_details()` gio chay OCR sync ngay trong tick thay vi chi schedule background cache.
- Follow-up perf: OCR sync gio chi doc strip gop mot lan; neu strip miss thi schedule per-slot fallback background, tranh block 2-3s moi tick.
- Tests: 91 passed (`.venv\Scripts\python.exe -m pytest tests -v`); py_compile passed cho `main.py`, `game_state.py`, `vision_core.py`, `board.py`, `launcher_ui.py`.

### Session 2026-04-24 (Realtime Buy Stability Follow-Up)

- Lam gi: doi buy-target OCR async path de realtime tick khong block EasyOCR sync tren thread chinh; strip OCR chay background truoc, slot fallback chay background neu strip cache con thieu slot.
- Fix: auto-buy dung config cost cho target da du confidence thay vi skip khi cost detector doc nham, fix log `Caitlyn cost mismatch slot=3 expected=1`.
- Fix: them regression test mua 2 target trung ten trong cung shop snapshot, vi du 2 Caitlyn o slot 1 va slot 5.
- Tests: 96 passed (`.venv\Scripts\python.exe -m pytest tests -v`); py_compile passed cho `main.py`, `game_state.py`, `vision_core.py`, `board.py`, `launcher_ui.py`.
