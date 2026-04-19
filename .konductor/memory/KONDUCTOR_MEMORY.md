# KONDUCTOR_MEMORY.md — Long-Term Constraints & Anti-Patterns

**Project:** TFT Bot V5 | **Set:** 17 (Space Gods)

---

## 🚫 Anti-Patterns (DO NOT DO)

### Vision & OCR
- **DON'T** hardcode UI regions without checking `board.py` first
- **DON'T** assume 1920x1080 — always use `get_scale_factor()` from `board.py`
- **DON'T** modify OCR thresholds without testing with `--diagnose`
- **DON'T** capture screenshots with `pyautogui` — use `mss` library

### Champion & Item Handling
- **DON'T** compare champion names directly — use `normalize_champion_name()`
- **DON'T** hardcode champion costs — use `CHAMPION_COSTS` from `config.py`
- **DON'T** assume item names match — use `normalize_item_name()` from `item_data.py`
- **DON'T** modify `ITEM_RECIPES` without updating component requirements

### Game State
- **DON'T** poll game state faster than 0.35s (phase detection interval)
- **DON'T** send inputs during combat phase (only during planning)
- **DON'T** click shop without checking `shop_locked` flag
- **DON'T** buy XP without verifying economy budget

### Economy
- **DON'T** roll below interest thresholds (10/20/30/40/50 gold)
- **DON'T** fast-8 without HP buffer (>50 HP recommended)
- **DON'T** slow-roll without level requirement met
- **DON'T** panic roll without checking `panic_hp` threshold

### Positioning
- **DON'T** position carries in corners without anti-assassin checks
- **DON'T** clump units together (spread positioning default)
- **DON'T** forget to adjust for shroud of darkness (anti-shroud mode)

### Code Quality
- **DON'T** commit without running `pytest tests/ -v`
- **DON'T** merge without `python main.py --diagnose` passing
- **DON'T** add dependencies without checking `requirements.txt`
- **DON'T** modify core modules (`main.py`, `vision.py`, `game_state.py`) without understanding phase-driven architecture

## ✅ Best Practices (ALWAYS DO)

### Before Coding
1. Read `KONDUCTOR.md` for context
2. Check `docs/CHECK_IN.md` for current task
3. Review `.konductor/memory/KONDUCTOR_ADR_HISTORY.md` for past decisions
4. Run `python main.py --diagnose` to understand current state

### During Development
1. Use type hints for new functions
2. Add tests in `tests/` for new features
3. Follow 4-space indentation, snake_case naming
4. Define `__all__` in each module
5. Log with `logging.getLogger(__name__)`

### After Changes
1. Run `pytest tests/ -v` — all tests must pass
2. Run `python main.py --diagnose` — verify no regressions
3. Update `docs/CHECK_IN.md` with progress
4. Commit with conventional commit message

### Debugging
1. Use `--debug` flag for overlay visualization
2. Check `logs/tft_bot.log` for runtime errors
3. Inspect `debug_frames/` for vision issues
4. Run `python main.py --calibration-report` for UI region checks

## 🧠 Learned Patterns

### Phase-Driven Automation
```
planning_phase → read snapshot → calculate economy → buy units → XP/reroll → position → log
combat_phase → poll only (no heavy logic)
carousel_phase → pick item based on priority
```

### Multi-Comp Pivot Logic
```
1. Load all comps from `comps/`
2. Score each comp by: tier + copies on board + item matches
3. Select highest score comp
4. Check `min_pivot_stage` / `max_pivot_stage` constraints
5. Pivot if score delta > threshold
```

### Item Combination
```
1. Detect item bench occupancy (10 slots)
2. Match components against templates in `assets/items/components/`
3. Check recipe requirements from `item_data.py`
4. Combine if 2 components match + carry champion exists
```

### Economy Optimization
```
Interest breakpoints: 10→+1, 20→+2, 30→+3, 40→+4, 50→+5 gold/round
Fast-8: Level 8 at stage 4-1 or 4-2
Slow-roll: Stay at level 7, max gold, roll excess above 50
Panic mode: HP < 35 → roll down to 20 gold, find upgrades
```

## ⚡ Token Optimization (Caveman Style)

When documenting or prompting AI:
- Use bullet points, not paragraphs
- Skip filler words ("the", "a", "is", "are")
- Use abbreviations: `UI`, `HP`, `XP`, `DPS`, `AOE`, `CC`
- Example: `- UI: Next.js + React` not `The user interface is built with Next.js and React`

## 🔐 Security & Compliance

- Uses `SendInput` (Windows API) for human-like input
- No memory injection, DLL hooks, or game file modification
- Vision-only detection (screen capture via `mss`)
- Random delays between actions (anti-detection)
- **Educational purposes only** — may violate Riot ToS

---

**Last Updated:** 2026-04-19
**Maintained By:** AI agents + human oversight
