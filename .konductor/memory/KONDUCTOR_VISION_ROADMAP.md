# KONDUCTOR_VISION_ROADMAP.md — Project Vision & Goals (Core Version)

**Project:** TFT Bot V5 Core — Auto Chess Automation
**Set:** 17 (Space Gods) | **Focus:** Buy, Roll, Positioning

---

## 🎯 Why This Project Exists

### Problem Statement

- TFT requires repetitive actions: buy units, roll, position
- Human players spend energy on mechanics, not strategy
- Existing bots are too complex or require constant tuning

### Solution (Core Version)

- **Phase-driven automation** — detect planning/combat phases
- **Economy AI** — optimize gold (fast-8, slow-roll, panic)
- **Auto buy** — purchase champions based on comp config
- **Auto roll** — reroll according to economy budget
- **Smart positioning** — adaptive, anti-assassin, anti-shroud
- **Item combination** — auto combine when components available

## 🏆 Success Criteria

### Functional Goals (Core)

- [x] Auto-detect round phases
- [x] Auto buy champions from shop
- [x] Roll/reroll shop per budget
- [x] Position units intelligently
- [x] Combine items automatically
- [x] Economy management (fast-8, slow-roll, panic)
- [x] Support custom compositions via JSON

### Quality Goals

- [x] Type hints throughout
- [x] Test suite (`tests/` — 37 passed)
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
- ✅ Economy engine
- ✅ Auto buy champions
- ✅ Auto roll/reroll
- ✅ Positioning AI
- ✅ Item combination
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

- [ ] GUI for comp selection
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
- Rolling shop
- Positioning units

Player focuses on:

- Strategic decisions (pivot timing, augments)
- Macro play (economy, timing windows)
- Learning without burnout

---

**Last Updated:** 2026-04-19
