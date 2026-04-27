# KONDUCTOR_MEMORY.md — Long-Term Constraints & Anti-Patterns (Core Version)

**Project:** TFT Bot V5 Core | **Set:** 17 (Space Gods)

---

## Current Core Runtime (2026-04-24)

- Core mode is manual buy + optional positioning only.
- No economy engine, no auto-roll, no item combining in active runtime.
- Active buy source of truth: `comps/buy_rules.json` with `mode=replace` by default.
- Realtime planning path: `main.py` -> `capture_shop_snapshot()` -> `GameStateMachine.run_realtime_shop_tick()`.
- EasyOCR loads in background via `OCRReaderProvider`; template fallback should work before OCR is ready.
- `--dry-run` is expected to prevent real input and should be used for runtime validation.
- Current verification baseline: 70 tests passed with `.venv\Scripts\python.exe -m pytest tests/ -v`.

## 🚫 Anti-Patterns (DO NOT DO)

### Vision & OCR

- **DON'T** hardcode UI regions — use `board.py`
- **DON'T** assume 1920x1080 — use `get_scale_factor()`
- **DON'T** modify OCR thresholds without testing
- **DON'T** use `pyautogui` for capture — use `mss`

### Champion Handling

- **DON'T** compare champion names directly — use `normalize_champion_name()`
- **DON'T** hardcode champion costs — use `CHAMPION_COSTS`
- **DON'T** reintroduce item logic into core unless the user explicitly asks

### Game State

- **DON'T** lower realtime shop tick below 0.10s without profiling evidence
- **DON'T** send inputs during combat phase
- **DON'T** click shop unless champion is in `buy_targets` and slot cost is confirmed
- **DON'T** reintroduce auto-XP/auto-roll unless the user explicitly asks

### Economy

- Economy is currently removed from core runtime.
- Treat old economy notes as archived context, not active behavior.
- Do not add economy gates back into auto-buy without explicit user request.

### Positioning

- **DON'T** position carries in corners without anti-assassin
- **DON'T** clump units (use spread positioning)
- **DON'T** forget anti-shroud adjustments

### Code Quality

- **DON'T** commit without running tests
- **DON'T** modify core modules without understanding phase architecture
- **DON'T** touch files in `archives/` — deprecated

## ✅ Best Practices (ALWAYS DO)

### Before Coding

1. Read `KONDUCTOR.md`
2. Check `docs/CHECK_IN.md`
3. Review `.konductor/memory/`

### During Development

1. Use type hints
2. Add tests for new features
3. Follow 4-space indentation, snake_case
4. Define `__all__` in modules
5. Use `logging.getLogger(__name__)`

### After Changes

1. Run `pytest tests/ -v` — all must pass
2. Update `docs/CHECK_IN.md`
3. Commit with conventional commit

### Debugging

1. Check `logs/tft_bot.log`
2. Inspect `debug_frames/`
3. Use `--dry-run` for testing without input

## 🧠 Learned Patterns

### Phase-Driven Automation

```
planning → read snapshot → economy → buy → XP/reroll → position → log
combat → poll only (no actions)
carousel → pick item priority
```

### Economy Optimization

```
Interest: 10→+1, 20→+2, 30→+3, 40→+4, 50→+5
Fast-8: Level 8 at stage 4-1
Slow-roll: Stay level 7, max gold, roll excess above 50
Panic: HP < 35 → roll down to 20g
```

### Item Combination

```
Removed from active core runtime.
Do not use old item bench APIs or `ITEM_RECIPES` as active contracts.
```

### Runtime Lessons 2026-04-24

- `--dry-run` must call `input_handler.set_dry_run()` before any input helpers are used.
- Capture origin must match the actual screenshot crop; input coordinates remain absolute desktop coordinates.
- `normalize_champion_name()` must canonicalize case-insensitively (`nami` -> `Nami`).
- Shop-name OCR regions should be cached; avoid importing `name_coords.py` every tick.
- Realtime shop scan logs should be throttled by shop signature to avoid log I/O becoming latency.
- Stale APIs from removed features, such as item bench regions, should be deleted instead of kept as broken compatibility.

## ⚡ Token Optimization

- Use bullet points
- Skip filler words
- Use abbreviations: `UI`, `HP`, `XP`

## 🔐 Security

- Uses `SendInput` (Windows API)
- No memory injection, DLL hooks
- Vision-only detection
- Random delays (anti-detection)
- **Educational purposes only**

---

**Last Updated:** 2026-04-24
