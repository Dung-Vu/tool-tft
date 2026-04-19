# KONDUCTOR_VISION_ROADMAP.md — Project Vision & Goals

**Project:** TFT Bot V5 — Auto Chess Automation  
**Set:** 17 (Space Gods) | **Patch:** 17.1+

---

## 🎯 Why This Project Exists

### Problem Statement
- TFT requires repetitive actions each round (buy units, XP, reroll, position, combine items)
- Human players spend mental energy on mechanics instead of strategy
- Existing bots are either too simple (fixed comps) or too complex (require constant tuning)
- AI agents suffer from "context amnesia" — forget project knowledge between sessions

### Solution
- **Phase-driven automation** — bot detects planning/combat/carousel phases automatically
- **Economy AI** — optimizes gold management (interest, fast-8, slow-roll, panic mode)
- **Item intelligence** — auto-combines items based on comp priority
- **Smart positioning** — adapts to opponent positioning (anti-assassin, anti-shroud)
- **Multi-comp brain** — pivots between comps based on items + board state
- **Persistent memory** — Konductor Workflow preserves knowledge across AI sessions

## 🏆 Success Criteria

### Functional Goals
- [x] Auto-detect round phases (planning/combat/carousel)
- [x] Execute economy plans (fast-8, slow-roll, interest optimization)
- [x] Combine items automatically when components available
- [x] Position units intelligently (adaptive modes)
- [x] Pivot between comps based on game state
- [x] Log analytics for post-game analysis
- [x] Support custom compositions via JSON configs
- [x] Calibration tool for UI regions
- [x] Diagnostic mode for troubleshooting

### Quality Goals
- [x] Type hints throughout codebase
- [x] Comprehensive test suite (`tests/`)
- [x] Modular architecture (vision, strategy, game_state separated)
- [x] Resolution scaling support (non-1920x1080)
- [x] LCU API integration (optional enhancement)
- [x] JSONL logging for rounds and games
- [x] Debug overlay for real-time visualization

### Developer Experience Goals
- [x] Konductor Workflow for AI agent memory
- [x] Clear documentation (README.md, AGENTS.md)
- [x] Setup wizard (`setup.py`)
- [x] Download scripts for templates
- [x] Calibration tools (`calibrate.py`, `capture_*.py`)
- [x] Diagnostic commands (`--diagnose`, `--calibration-report`)

## 📈 Roadmap

### V5 (Current) — Phase-Driven Automation
- ✅ Auto phase detection
- ✅ Economy engine
- ✅ Item management
- ✅ Smart positioning
- ✅ Multi-comp brain
- ✅ Analytics logging
- ✅ Konductor Workflow integration

### V5.1 — Enhanced Vision
- [ ] Opponent board detection (scout positioning)
- [ ] Augment selection AI (read augment text via OCR)
- [ ] Carousel item detection (real-time item ID)
- [ ] Health bar OCR (track opponent HP)
- [ ] Level detection for all players (leaderboard OCR)

### V5.2 — Advanced Strategy
- [ ] Dynamic pivot timing (not just stage-based)
- [ ] Scout-aware positioning (counter specific opponents)
- [ ] Augment synergy scoring (pick augments that boost comp)
- [ ] Item flexibility (build intermediate items, not just BiS)
- [ ] Level bias optimization (when to skip levels)

### V5.3 — Quality of Life
- [ ] GUI for comp selection and configuration
- [ ] Real-time stats overlay (DPS, damage taken, etc.)
- [ ] Discord webhook notifications (game end, placement)
- [ ] Replay export (JSON format for analysis)
- [ ] Cloud sync for configs and analytics

### V6 (Future) — Multi-Set Support
- [ ] Set 18 compatibility (when released)
- [ ] Set rotation auto-detection
- [ ] Cross-set champion/item mapping
- [ ] Historical analytics across sets

## 🎓 Learning Objectives

### For Developers
- Learn computer vision fundamentals (template matching, OCR)
- Understand game state machines and phase-driven automation
- Practice economy optimization algorithms
- Study positioning AI and heuristic decision-making
- Experience with real-time input automation

### For AI Agents
- Understand project architecture and file structure
- Follow established patterns (phase loop, economy logic)
- Respect guardrails and anti-patterns
- Contribute to persistent memory (update this file)
- Use token-efficient communication (caveman style)

## 🌟 Vision Statement

> **"Automate the mechanics, amplify the strategy."**

TFT Bot V5 handles repetitive mechanics so players can focus on:
- Strategic decision-making (when to pivot, which augments to pick)
- Learning macro play (economy management, timing windows)
- Enjoying the game without burnout from repetitive actions

The bot is a **teaching tool**, not a replacement for skill development.

---

**Last Updated:** 2026-04-19  
**Next Review:** After Set 18 release or major feature addition
