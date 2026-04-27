# KONDUCTOR_VISION_ROADMAP.md — Project Vision & Goals (Core Version)

**Project:** TFT Bot V5 Core — Auto Chess Automation
**Set:** 17 (Space Gods) | **Focus:** Manual Buy, Realtime Shop Scan, Optional Positioning

---

## 🎯 Why This Project Exists

### Problem Statement

- TFT requires repetitive actions: buy units, roll, position
- Human players spend energy on mechanics, not strategy
- Existing bots are too complex or require constant tuning

### Solution (Core Version)

- **Phase-driven automation** — detect planning/combat phases
- **Manual buy rules** — purchase champions from user-controlled `buy_rules.json`
- **Realtime shop scan** — keep buying targets during planning without restarting bot
- **Smart positioning** — adaptive, anti-assassin, anti-shroud
- **Simple core** — no economy, no auto-roll, no item combining

## 🏆 Success Criteria

### Functional Goals (Core)

- [x] Auto-detect round phases
- [x] Auto buy champions from shop
- [x] Position units intelligently
- [x] Support custom compositions via JSON
- [x] Hot-reload manual buy rules
- [x] Realtime shop tick during planning
- [x] Dry-run mode that does not send real input
- [x] Background EasyOCR loading with template fallback

### Quality Goals

- [x] Type hints throughout
- [x] Test suite (`tests/` — 70 passed)
- [x] Modular architecture
- [x] Resolution scaling support
- [x] Debug frame saving

### Developer Experience Goals

- [x] Konductor Workflow for AI memory
- [x] Clear documentation
- [x] Simplified core (no bloat)

## 📈 Roadmap

### V5 Core (Current)

- ✅ Auto phase detection
- ✅ Manual buy champions
- ✅ Realtime shop scan
- ✅ Hot-reload buy rules
- ✅ Optional positioning AI
- ✅ Dry-run verification
- ✅ Konductor Workflow

### V5.1 — Enhanced Vision

- [ ] Opponent board detection (scout)
- [ ] Augment selection AI
- [ ] Carousel item detection
- [ ] Health bar OCR

### V5.2 — Advanced Strategy

- [ ] Dynamic pivot timing
- [ ] Scout-aware positioning
- [ ] Augment synergy scoring

### V5.3 — Quality of Life

- [x] GUI for manual buy list
- [ ] In-game status overlay
- [ ] Discord webhook notifications
- [ ] Replay export

### V6 — Multi-Set Support

- [ ] Set 18 compatibility
- [ ] Cross-set champion mapping

## 🎓 Learning Objectives

### For Developers

- Computer vision (template matching, OCR)
- Game state machines
- Economy optimization
- Positioning AI heuristics

### For AI Agents

- Understand architecture
- Follow patterns (phase loop, economy)
- Respect guardrails
- Update memory files

## 🌟 Vision Statement

> **"Automate mechanics, amplify strategy."**

Core bot handles:

- Buying champions
- Realtime target scanning
- Positioning units when enabled

Player focuses on:

- Strategic decisions (pivot timing, augments)
- Macro play (economy, rolling, timing windows)
- Learning without burnout

---

**Last Updated:** 2026-04-24
