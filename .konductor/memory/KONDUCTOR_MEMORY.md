# KONDUCTOR_MEMORY.md — Long-Term Constraints & Anti-Patterns (Core Version)

**Project:** TFT Bot V5 Core | **Set:** 17 (Space Gods)

---

## 🚫 Anti-Patterns (DO NOT DO)

### Vision & OCR

- **DON'T** hardcode UI regions — use `board.py`
- **DON'T** assume 1920x1080 — use `get_scale_factor()`
- **DON'T** modify OCR thresholds without testing
- **DON'T** use `pyautogui` for capture — use `mss`

### Champion & Item Handling

- **DON'T** compare champion names directly — use `normalize_champion_name()`
- **DON'T** hardcode champion costs — use `CHAMPION_COSTS`
- **DON'T** assume item names match — use `normalize_item_name()`
- **DON'T** modify `ITEM_RECIPES` without updating components

### Game State

- **DON'T** poll faster than 0.35s
- **DON'T** send inputs during combat phase
- **DON'T** click shop without checking `shop_locked`
- **DON'T** buy XP without checking economy budget

### Economy

- **DON'T** roll below interest thresholds (10/20/30/40/50)
- **DON'T** fast-8 without HP buffer (>50 HP)
- **DON'T** slow-roll without level requirement met
- **DON'T** panic roll without checking `panic_hp`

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
1. Detect item bench (10 slots)
2. Match components against templates
3. Check recipe in `item_data.py`
4. Combine if 2 components match
```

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

**Last Updated:** 2026-04-19
