# Hướng Dẫn Sử Dụng Konductor Workflow

**Project:** TFT Bot V5  
**Framework:** Konductor Workflow v0.2.10  
**Installed:** 2026-04-19

---

## 🎯 Konductor Workflow Là Gì?

Konductor là một **AI Orchestration Workflow** — hệ thống memory và coordination dựa trên Markdown cho AI coding agents, sống ngay trong local repository của bạn.

### Tại Sao Dùng Nó?

- **Giải quyết context amnesia** — AI agents nhớ project giữa các sessions
- **Không cloud dependencies** — plain Markdown files trong Git repo
- **Token efficient** — "caveman style" communication giảm token usage
- **Transparent** — inspect chính xác những gì AI biết và quyết định
- **Universal** — works với Claude, Gemini, Cursor, Trae, bất kỳ AI agent nào

---

## 📁 File Structure

```
d:\tool-tft\
├── KONDUCTOR.md                          # ⭐ Main contract (ĐỌC ĐẦU TIÊN)
├── docs/
│   ├── CHECK_IN.md                       # Current task & progress
│   ├── CUSTOM_SKILLS.md                  # Project-specific skills
│   ├── GUARDRAILS.md                     # AI agent guardrails
│   ├── KONDUCTOR_SETUP.md                # Hướng dẫn này
│   └── ...                               # Documentation khác
└── .konductor/
    ├── KONDUCTOR_VERSION.json            # Version tracking
    └── memory/
        ├── KONDUCTOR_MEMORY.md           # Long-term constraints & anti-patterns
        ├── KONDUCTOR_VISION_ROADMAP.md   # Project vision & goals
        └── KONDUCTOR_ADR_HISTORY.md      # Architecture decision records
```

---

## 🔄 AI Agent Workflow (9-Step Metacognitive Loop)

### Trước Khi Coding

1. **Load Context** — Đọc `KONDUCTOR.md` + `.konductor/memory/` files
2. **Clarify & Plan** — Hiểu task, tạo plan
3. **Check In** — Update `docs/CHECK_IN.md` với current task

### Trong Quá Trình Làm

4. **Execute** — Implement the plan
5. **Reflect** — Review results, check for issues

### Sau Khi Hoàn Thành

6. **Persist Memory** — Update memory files với learnings
7. **Loop** — Repeat for next task

---

## 📖 File Descriptions

### KONDUCTOR.md (Main Contract)

**Mục đích:** Quick reference cho AI agents — repo role, stack, mission, rules

**Contents:**

- Repo role and mission
- Tech stack overview
- Core rules and guardrails
- Key files reference
- Hotkeys and commands
- Current state summary

**Khi Nào Update:**

- Adding new core modules
- Changing tech stack
- New guardrails or constraints
- Major feature additions

### docs/CHECK_IN.md (Short-Term Memory)

**Mục đích:** Track current session progress and next steps

**Contents:**

- Current task
- Completed items (checkboxes)
- In-progress items
- Next steps
- Session notes
- WIP / blockers

**Khi Nào Update:**

- Start of each AI session
- After completing tasks
- When context switching
- End of session

### .konductor/memory/KONDUCTOR_MEMORY.md (Long-Term Constraints)

**Mục đích:** Learned patterns, anti-patterns, best practices

**Contents:**

- Anti-patterns (DO NOT DO)
- Best practices (ALWAYS DO)
- Learned patterns
- Token optimization guide
- Security & compliance notes

**Khi Nào Update:**

- After discovering new anti-patterns
- Learning from mistakes
- Adding best practices
- Pattern refinements

### .konductor/memory/KONDUCTOR_VISION_ROADMAP.md (Project Vision)

**Mục đích:** Long-term goals, roadmap, success criteria

**Contents:**

- Why this project exists
- Success criteria (functional, quality, DX goals)
- Roadmap (V5, V5.1, V5.2, V6)
- Learning objectives
- Vision statement

**Khi Nào Update:**

- Adding new roadmap items
- Achieving milestones
- Changing project direction
- New learning objectives

### .konductor/memory/KONDUCTOR_ADR_HISTORY.md (Architecture Decisions)

**Mục đích:** Historical record of significant architectural decisions

**Contents:**

- ADRs với format: Context → Decision → Architecture → Consequences → Implementation
- Current ADRs:
    - ADR-001: Phase-Driven Automation
    - ADR-002: Resolution Scaling
    - ADR-003: Champion Name Normalization
    - ADR-004: Multi-Comp Pivot Library
    - ADR-005: Economy Engine with Panic Mode
    - ADR-006: Item Combination
    - ADR-007: Smart Positioning
    - ADR-008: Analytics Logging
    - ADR-009: Konductor Workflow Integration

**Khi Nào Update:**

- Making significant architectural changes
- Adding new core patterns
- Refactoring major systems
- New design decisions

---

## 🚀 Usage Examples

### Cho AI Agents (IDE Prompt)

Khi starting a new session với AI coding agent:

```
@KONDUCTOR.md

Task: [Describe your task]

I've read the project contract and memory files.
Here's my plan:
1. [Step 1]
2. [Step 2]
3. [Step 3]

Let me check in and start implementation.
```

### Cho Humans (Manual Workflow)

1. **Start session:**

    ```
    Open docs/CHECK_IN.md
    Update "Current Task" section
    Check off completed items from last session
    ```

2. **Work on task:**

    ```
    Reference KONDUCTOR.md for context
    Check KONDUCTOR_MEMORY.md for anti-patterns
    Review ADR_HISTORY.md for related decisions
    ```

3. **End session:**
    ```
    Update docs/CHECK_IN.md with progress
    Move items from "In Progress" to "Completed"
    Add "Next Steps" for continuity
    Commit changes with message
    ```

---

## ✨ Token Optimization (Caveman Style)

Konductor enforces token-efficient communication:

### ❌ Bad (Verbose)

```
The user interface is built with Next.js and React, which provides
a modern and responsive user experience for end users.
```

**Token count:** ~45 tokens

### ✅ Good (Caveman Style)

```
- UI: Next.js + React
- Responsive, modern UX
```

**Token count:** ~15 tokens (67% reduction)

### Guidelines

- Use bullet points, not paragraphs
- Skip filler words ("the", "a", "is", "are")
- Use abbreviations: `UI`, `HP`, `XP`, `DPS`, `AOE`, `CC`
- Example: `- State: Zustand` not `The state management library is Zustand`

---

## 🛡️ Guardrails

### Enforcement Rules

1. **NO Browser Tools**
    - Don't use browser automation during coding sessions
    - Use headless Playwright tests for verification only

2. **ALWAYS Run Tests**
    - `pytest tests/ -v` after code changes
    - No commits without passing tests

3. **ALWAYS Diagnose**
    - `python main.py --diagnose` before deployment
    - Verify no regressions

4. **NEVER Modify Names Without Updating**
    - Champion names → update `config.py`
    - Item names → update `item_data.py`

5. **ALWAYS Use Normalization**
    - `normalize_champion_name()` for comparisons
    - `get_scale_factor()` for coordinates

---

## 📊 Benefits for TFT Bot Project

### Context Preservation

- AI remembers champion names, item recipes, comp strategies
- No re-explaining economy logic (fast-8 vs slow-roll)
- Positioning modes understood across sessions

### Pattern Consistency

- Anti-patterns documented (what NOT to do)
- Best practices reinforced (ALWAYS do)
- Architecture decisions preserved (why we did it)

### Multi-Agent Coordination

- Different AI agents (Claude, Gemini, Cursor) share same context
- Handoffs between sessions seamless
- Team members understand project state instantly

### Quality Assurance

- Guardrails prevent common mistakes
- Tests required before commits
- Diagnosis mandatory before deployment

---

## 🔧 Maintenance

### Weekly Tasks

- Review `docs/CHECK_IN.md` — archive old sessions
- Update `KONDUCTOR_MEMORY.md` — add new learnings
- Refresh `KONDUCTOR_VISION_ROADMAP.md` — mark completed milestones

### Per-Session Tasks

- Update `docs/CHECK_IN.md` at session start
- Check off completed items
- Add new next steps

### Per-Major-Change Tasks

- Create new ADR in `KONDUCTOR_ADR_HISTORY.md`
- Update `KONDUCTOR.md` if stack/rules change
- Bump version in `.konductor/KONDUCTOR_VERSION.json`

---

## 📚 Resources

- **Official Docs:** [alphabits.team](https://alphabits.team)
- **NPM Package:** [konductor-workflow](https://www.npmjs.com/package/konductor-workflow)
- **Blog Post:** [Konductor Workflow Release](https://alphabits.team/news/blog/konductor-workflow-release-the-ai-agent-framework-we-built-for-ourselves)
- **Vietnamese:** [Giới thiệu Konductor](https://alphabits.team/news/blog/gioi-thieu-konductor-ai-workflow-opensource)

---

**Questions?** Đọc `KONDUCTOR.md` first, sau đó check `docs/CHECK_IN.md` for current context.
