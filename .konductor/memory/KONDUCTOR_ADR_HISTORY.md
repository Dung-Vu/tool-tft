# KONDUCTOR_ADR_HISTORY.md — Architecture Decision Records

**Project:** TFT Bot V5  
**Format:** Embedded ADRs (Markdown)

---

## ADR-001: Phase-Driven Automation Architecture

**Date:** 2026-03-15  
**Status:** Accepted  
**Context:** V4 bot used fixed-interval polling and manual SPACE key triggers

### Decision
Migrate from `manual SPACE / fixed interval scan` to `phase-driven automation`.

### Architecture
```
while running:
    snapshot = capture_ui()
    phase = detect_phase(snapshot)  # planning/combat/carousel

    if phase == PLANNING and new_round_detected:
        execute_round_logic()
    elif phase == COMBAT:
        poll_only()  # lightweight, no heavy logic
    elif phase == CAROUSEL:
        pick_item()
```

### Consequences
- ✅ Reduces CPU usage (no unnecessary polling during combat)
- ✅ More natural timing (mimics human player behavior)
- ✅ Cleaner state machine (planning → combat → carousel transitions)
- ⚠️ Requires reliable phase detection (OCR for stage/timer)
- ⚠️ Must handle edge cases (timer glitches, OCR failures)

### Implementation
- `vision.py`: `detect_game_phase()` function
- `game_state.py`: phase transition logic
- `main.py`: phase-driven main loop

---

## ADR-002: Resolution Scaling with get_scale_factor()

**Date:** 2026-03-20  
**Status:** Accepted  
**Context:** Hardcoded 1920x1080 coordinates break on non-standard resolutions

### Decision
Implement dynamic resolution scaling via `get_scale_factor()` and `scale_coordinate()`.

### Architecture
```python
# board.py
def get_scale_factor():
    screen_width, screen_height = get_screen_resolution()
    return screen_width / 1920, screen_height / 1080

def scale_coordinate(x, y):
    scale_x, scale_y = get_scale_factor()
    return int(x * scale_x), int(y * scale_y)
```

### Consequences
- ✅ Supports non-1920x1080 resolutions
- ✅ Single source of truth for coordinates
- ⚠️ Requires calibration for accurate scaling
- ⚠️ Slight performance overhead (negligible)

### Implementation
- `board.py`: scaling functions
- All coordinate usage must call `scale_coordinate()`

---

## ADR-003: Champion Name Normalization

**Date:** 2026-03-25  
**Status:** Accepted  
**Context:** Champion names have inconsistent formatting (apostrophes, spaces)

### Problem
- UI shows: `Kai'Sa`, `Cho'Gath`, `Rek'Sai`, `Twisted Fate`, `Miss Fortune`
- Config files use: `Kaisa`, `ChoGath`, `RekSai`, `TwistedFate`, `MissFortune`
- Asset files use: `KaiSa.png`, `ChoGath.png`, etc.

### Decision
Implement `normalize_champion_name()` function to canonicalize all names.

### Architecture
```python
def normalize_champion_name(name: str) -> str:
    # Remove apostrophes, spaces, special chars
    compact = re.sub(r"[^A-Za-z0-9]", "", name)
    # Apply alias map (handles edge cases)
    if compact in _NORMALIZED_ALIAS_MAP:
        return _NORMALIZED_ALIAS_MAP[compact]
    return compact
```

### Consequences
- ✅ No more mismatch errors
- ✅ Config files can use any naming style
- ✅ Asset files matched reliably
- ⚠️ Must maintain `_NORMALIZED_ALIAS_MAP` for edge cases

### Implementation
- `config.py`: `normalize_champion_name()` function
- Used in: `load_comp()`, `should_buy()`, `get_buy_priority()`

---

## ADR-004: Multi-Comp Pivot Library

**Date:** 2026-04-01  
**Status:** Accepted  
**Context:** Fixed single-comp bots can't adapt to item/board state

### Decision
Support multiple compositions in `comps/` folder with auto-pivot logic.

### Architecture
```python
# Load all comps
comps = load_comp_library("comps/")

# Score each comp
for comp in comps:
    score = calculate_comp_score(comp, board_state, items)
    # Factors: tier, copies on board, item matches, stage constraints

# Select best comp
best_comp = max(comps, key=lambda c: c.score)

# Check pivot constraints
if can_pivot(best_comp, current_stage):
    active_comp = best_comp
```

### Consequences
- ✅ Adapts to game state (items, board strength)
- ✅ Supports diverse strategies (fast-8, slow-roll, fast-9)
- ✅ Easy to add new comps (drop JSON in `comps/`)
- ⚠️ Requires careful comp design (tier ratings, stage constraints)
- ⚠️ Scoring algorithm must be balanced

### Implementation
- `config.py`: `load_comp_library()`, comp scoring logic
- `strategy.py`: `MultiCompBrain` class
- `comps/`: JSON comp files with metadata

---

## ADR-005: Economy Engine with Panic Mode

**Date:** 2026-04-05  
**Status:** Accepted  
**Context:** Simple economy logic (always hold 50) loses games on low HP

### Decision
Implement economy engine with multiple strategies and panic mode.

### Strategies
- **fast_8**: Level 8 at stage 4-1/4-2, roll down to 20-30 gold
- **slow_roll**: Stay level 7, hold 50+, roll excess gold
- **level_bias**: Prioritize levels over rolls (early game)

### Panic Mode
```python
if hp < panic_hp_threshold (35):
    economy.strategy = "panic"
    economy.gold_to_hold = panic_roll_gold (16)
    economy.roll_excess = True
```

### Consequences
- ✅ Survives low-HP situations (panic rolls for upgrades)
- ✅ Optimizes interest breakpoints (10/20/30/40/50)
- ✅ Adapts to game state (fast-8 vs slow-roll)
- ⚠️ Requires accurate HP detection (OCR or LCU API)
- ⚠️ Must tune thresholds per comp (fast-8 vs slow-roll)

### Implementation
- `strategy.py`: `EconomyEngine` class
- `config.py`: `DEFAULT_ECONOMY_CONFIG`, comp-specific economy settings

---

## ADR-006: Item Combination with Template Matching

**Date:** 2026-04-08  
**Status:** Accepted  
**Context:** Manual item combination is error-prone and tedious

### Decision
Implement auto-combine using template matching for item components.

### Architecture
```python
# Load component templates from assets/items/components/
component_templates = load_component_templates()

# Detect item bench occupancy (10 slots)
item_bench = detect_item_bench(snapshot)

# Match each item against templates
for slot in item_bench:
    if slot.occupied:
        component = match_template(slot.image, component_templates)
        item_bench_components.append(component)

# Check recipe requirements
for recipe_item, components in ITEM_RECIPES.items():
    if set(components).issubset(set(item_bench_components)):
        can_combine.append(recipe_item)
```

### Consequences
- ✅ Auto-combines BiS items for carries
- ✅ Supports all 40+ item recipes
- ✅ Handles component matching robustly
- ⚠️ Requires component templates (download or capture)
- ⚠️ Lighting/patch changes may affect match accuracy

### Implementation
- `vision.py`: item bench detection, template matching
- `item_data.py`: `ITEM_RECIPES` dictionary
- `assets/items/components/`: component template images

---

## ADR-007: Smart Positioning with Adaptive Modes

**Date:** 2026-04-10  
**Status:** Accepted  
**Context:** Fixed positioning fails against assassins and shroud of darkness

### Decision
Implement positioning AI with multiple adaptive modes.

### Modes
- **adaptive**: Default, spreads units, protects carries
- **anti-assassin**: Corners for carries, bodyguards around
- **anti-shroud**: Staggered positioning, avoids clumping
- **spread**: Maximum spread for AOE avoidance

### Architecture
```python
def position_units(comp, board_state, mode):
    if mode == "anti_assassin":
        # Put carries in corners, tanks in front
        # Bodyguards adjacent to carries
        pass
    elif mode == "anti_shroud":
        # Stagger units, avoid clumping
        # Spread across board width
        pass
    elif mode == "spread":
        # Maximum spread for AOE avoidance
        pass
    else:  # adaptive
        # Default balanced positioning
        pass
```

### Consequences
- ✅ Counters specific threats (assassins, shroud, AOE)
- ✅ Protects carries better
- ✅ Improves consistency (less positioning RNG)
- ⚠️ Requires opponent scout info for optimal play
- ⚠️ Must tune positioning per comp archetype

### Implementation
- `strategy.py`: `PositioningAI` class
- `config.py`: `DEFAULT_POSITIONING_CONFIG`, comp-specific settings

---

## ADR-008: Analytics Logging with JSONL

**Date:** 2026-04-12  
**Status:** Accepted  
**Context:** No visibility into bot performance or decision quality

### Decision
Implement analytics logging with JSONL format for rounds and games.

### Log Structure
```json
// Round log (logs/tft_rounds.jsonl)
{"round": 1, "stage": "2-1", "gold": 50, "level": 5, "hp": 100, "actions": [...], "comp": "KaisaFast8"}

// Game log (logs/tft_games.jsonl)
{"game_id": "abc123", "placement": 1, "augments": [...], "duration": 1800, "total_rounds": 25}
```

### Consequences
- ✅ Post-game analysis (placement vs comp, economy efficiency)
- ✅ Debugging decision quality (why did bot roll at 3-2?)
- ✅ Performance tracking over time (win rate, avg placement)
- ⚠️ Log files can grow large (need rotation)
- ⚠️ Must balance detail vs performance

### Implementation
- `analytics.py`: `AnalyticsLogger` class
- `game_state.py`: log round events
- `logs/`: JSONL log files

---

## ADR-009: Konductor Workflow Integration

**Date:** 2026-04-19  
**Status:** Accepted  
**Context:** AI agents suffer from "context amnesia" between sessions

### Decision
Integrate Konductor Workflow for persistent AI memory using Markdown files.

### File Structure
```
repo-root/
├── KONDUCTOR.md                          # Main contract (role, stack, rules)
├── docs/
│   └── CHECK_IN.md                       # Short-term working memory
└── .konductor/
    └── memory/
        ├── KONDUCTOR_MEMORY.md           # Long-term constraints & anti-patterns
        ├── KONDUCTOR_VISION_ROADMAP.md   # Project vision & goals
        └── KONDUCTOR_ADR_HISTORY.md      # Architecture decision records
```

### Metacognitive Loop (9 steps)
1. Load context (KONDUCTOR.md + memory files)
2. Clarify and plan
3. Check in (update docs/CHECK_IN.md)
4. Execute task
5. Reflect on results
6. Persist memory (update memory files)
7. Loop

### Consequences
- ✅ Persistent knowledge across AI sessions
- ✅ No re-onboarding required
- ✅ Transparent AI reasoning (inspectable Markdown)
- ✅ Token-efficient communication (caveman style)
- ⚠️ Requires discipline to maintain documentation
- ⚠️ Must update memory files after significant changes

### Implementation
- Manual setup (no code changes required)
- AI agents read/write Markdown files
- Tag `@KONDUCTOR.md` at start of every session

---

## ADR-010: Core Runtime Simplification and Realtime Manual Buy

**Date:** 2026-04-24  
**Status:** Accepted  
**Context:** User needs fast manual retargeting without stopping/restarting bot, and old economy/item architecture no longer matches active core runtime.

### Decision
Use `comps/buy_rules.json` as the active buy source of truth and keep runtime focused on manual buy + optional positioning.

### Architecture
```python
while running:
    core_snapshot = capture_core_snapshot(...)
    maybe_reload_buy_rules()

    if auto_mode and core_snapshot.is_planning():
        shop_snapshot = capture_shop_snapshot(..., buy_targets=game.buy_targets)
        game.run_realtime_shop_tick(shop_snapshot)

    if new_round and auto_positioning:
        full_snapshot = capture_ui_snapshot(...)
        position_units(full_snapshot)
```

### Consequences
- ✅ User can edit auto-buy targets while bot is running.
- ✅ Startup is faster because EasyOCR loads in background via `OCRReaderProvider`.
- ✅ Shop scan avoids repeated config imports by caching name OCR regions.
- ✅ Logs stay usable because repeated unchanged shop scans are throttled.
- ✅ `--dry-run` is a real safety path for runtime validation.
- ⚠️ Auto-buy intentionally does not use economy or bench/board-space gates.
- ⚠️ Slot cost must still be confirmed to reduce false-buy risk.

### Implementation
- `main.py`: hot-reload buy rules, `OCRReaderProvider`, shop-only capture origin.
- `launcher_ui.py`: quick target entry + auto-save.
- `vision_core.py`: target template shortcut, OCR region caching.
- `game_state.py`: realtime shop tick, duplicate-buy debounce, throttled scan logs.
- `config.py`: case-insensitive champion canonicalization, default buy mode `replace`.

---

## Future ADRs (TBD)

- [ ] Opponent scout integration
- [ ] Augment selection AI
- [ ] GUI for comp selection
- [ ] Discord webhook notifications
- [ ] Multi-set support architecture

---

**Last Updated:** 2026-04-24  
**Maintained By:** AI agents + human oversight
