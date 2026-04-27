# Repository Guidelines — Hướng Dẫn Repository (Core Version)

## 🧠 Konductor Workflow Integration

Project này dùng **Konductor Workflow** cho AI agent memory. Trước khi code:

1. **Đọc** `@KONDUCTOR.md` — main contract
2. **Check** `docs/CHECK_IN.md` — current progress
3. **Review** `.konductor/memory/` — constraints

### Konductor File Structure

```
d:\tool-tft\
├── KONDUCTOR.md                          # Main contract
├── docs/
│   ├── CHECK_IN.md                       # Session progress
│   ├── GUARDRAILS.md                     # Safety rules
│   └── CUSTOM_SKILLS.md                  # Project skills
└── .konductor/
    └── memory/
        ├── KONDUCTOR_MEMORY.md           # Anti-patterns
        ├── KONDUCTOR_VISION_ROADMAP.md   # Vision
        └── KONDUCTOR_ADR_HISTORY.md      # Architecture decisions
```

### AI Agent Workflow

1. Load context → 2. Plan → 3. Execute → 4. Test → 5. Commit

**Guardrails:** KHÔNG browser tools. LUÔN chạy tests.

### Sub-Agent Usage

This repo grants standing authorization to use Codex-native sub-agents. When
the user is working with Codex in this repo, the parent agent may proactively
spawn `explorer` or `worker` agents without asking for extra permission each
time.

Sub-agents may be used across any file, module, or folder when the task scope
benefits from parallel investigation or implementation. This authorization
does not bypass repo guardrails, filesystem sandbox limits, or explicit user
instructions. The parent agent owns planning, integration, final review, and
test execution.

Default KRouter model policy:

- Parent/main agent: `gpt-5.5` with `model_reasoning_effort = "high"`
- Sub-agent workers/explorers: `gpt-5.3-codex` with high reasoning effort
- Use a different sub-agent model only when the user requests it or the task
  clearly needs a different latency/cost/reasoning tradeoff.

#### Allowed Roles

| Role       | Use For                                      | Write Access |
| ---------- | -------------------------------------------- | ------------ |
| `explorer` | Read-only repo investigation, architecture lookup, test discovery | None |
| `worker`   | Bounded implementation in assigned files/modules | Explicit assigned scope only |

Prefer using sub-agents proactively for repo investigation, test discovery,
multi-file analysis, and bounded implementation work. Do not delegate urgent
blocking work if the next parent-agent step must wait for it; do that work
locally. Spawn workers only when each worker has a clear write scope, and tell
workers they are not alone in the codebase.

#### Required Prompt Rules

Every sub-agent prompt must inherit these repo rules:

- Read `KONDUCTOR.md`, `docs/CHECK_IN.md`, and `.konductor/memory/` first.
- Do not use browser tools.
- Do not touch `archives/` unless the user explicitly asks for archive work.
- Respect `get_scale_factor()` for coordinates.
- Use `normalize_champion_name()` for champion comparisons.
- Preserve module `__all__` exports and use type hints where practical.
- Do not revert user changes or edits made by other agents.

#### Prompt Template

```text
Role: <explorer|worker>
Context: Read KONDUCTOR.md, docs/CHECK_IN.md, and .konductor/memory/ first.
Repo rules: No browser tools. Do not touch archives/. Do not revert user or
other-agent changes. Respect get_scale_factor(), normalize_champion_name(),
__all__, and type hints.

Owned files/modules:
- <explicit paths or "read-only">

Task:
- <bounded task>

Expected output:
- <findings or changed files>
- <tests/verification performed or why not run>
```

---

## Project Structure (Core Version)

Flat Python app cho TFT automation. Focus: **buy, roll, positioning**.

### Core Modules

| File               | Purpose                         |
| ------------------ | ------------------------------- |
| `main.py`          | Entry point, phase polling      |
| `vision_core.py`   | Shop/champion/board detection   |
| `game_state.py`    | State machine, orchestrator     |
| `strategy.py`      | Economy, positioning, items     |
| `config.py`        | Champion DB, comp loader        |
| `board.py`         | Coordinates, resolution scaling |
| `input_handler.py` | Mouse/keyboard (SendInput)      |
| `bot_types.py`     | Data types (dataclasses)        |
| `item_data.py`     | Item recipes                    |
| `exceptions.py`    | Custom exceptions               |

### Assets & Config

| Folder/File         | Contents                  |
| ------------------- | ------------------------- |
| `assets/champions/` | 65 PNG templates (Set 17) |
| `assets/items/`     | 10 component templates    |
| `assets/digits/`    | OCR digit templates       |
| `comps/*.json`      | Team compositions         |

### Archived (DON'T MODIFY)

`archives/` folder contains deprecated files:

- LCU integration
- Analytics/debug
- Calibration tools
- Setup scripts
- vision_v2 (experimental)

---

## Build & Run

```powershell
# Setup
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Run bot
python main.py --comp comps\kaisa_fast8.json

# Run tests
pytest tests/ -v
```

---

## Hotkeys

| Key     | Action           |
| ------- | ---------------- |
| `F1`    | Toggle AUTO MODE |
| `SPACE` | Manual round     |
| `R`     | Reroll shop      |
| `F`     | Buy XP           |
| `ESC`   | Quit             |

---

## Coding Style

- 4-space indentation
- Type hints where practical
- `snake_case` for functions/modules
- `UPPER_SNAKE_CASE` for constants
- `__all__` in each module
- Conventional commits: `feat:`, `fix:`, `chore:`

---

## Configuration

- `board.py` — resolution scaling via `get_scale_factor()`
- `config.py` — champion costs, name normalization
- `comps/*.json` — team composition configs

---

## 📚 Documentation

| File                    | Purpose           |
| ----------------------- | ----------------- |
| `KONDUCTOR.md`          | Main contract     |
| `docs/CHECK_IN.md`      | Progress tracking |
| `docs/GUARDRAILS.md`    | Safety rules      |
| `docs/CUSTOM_SKILLS.md` | Project skills    |

**Note:** Technical terms in English for searchability.
