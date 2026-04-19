# Repository Guidelines — Hướng Dẫn Repository

## 🧠 Konductor Workflow Integration

Project này dùng **Konductor Workflow** cho AI agent memory và coordination. Trước khi code:

1. **Đọc** `@KONDUCTOR.md` — main contract (role, stack, rules)
2. **Check** `docs/CHECK_IN.md` — current task và progress
3. **Review** `.konductor/memory/` — long-term constraints và decisions

### Konductor File Structure

```
d:\tool-tft\
├── KONDUCTOR.md                          # Main contract
├── docs/
│   ├── CHECK_IN.md                       # Short-term working memory
│   ├── GUARDRAILS.md                     # AI agent guardrails
│   ├── CUSTOM_SKILLS.md                  # Project-specific skills
│   └── KONDUCTOR_SETUP.md                # Usage guide
└── .konductor/
    ├── KONDUCTOR_VERSION.json            # Version tracking
    └── memory/
        ├── KONDUCTOR_MEMORY.md           # Constraints & anti-patterns
        ├── KONDUCTOR_VISION_ROADMAP.md   # Project vision & goals
        └── KONDUCTOR_ADR_HISTORY.md      # Architecture decisions
```

### AI Agent Workflow (9-Step Loop)

1. Load context → 2. Clarify & plan → 3. Check in → 4. Execute → 5. Reflect → 6. Persist memory → 7. Loop

**Token Optimization:** Dùng "caveman style" — bullet points, abbreviations, không filler words.

**Guardrails:** KHÔNG browser tools khi coding. LUÔN chạy tests sau changes.

---

## Project Structure & Module Organization

Đây là flat Python application cho TFT automation bot. Core runtime modules ở repo root: `main.py` là entry point, `vision.py` handle image matching, `game_state.py` và `strategy.py` drive decisions, `input_handler.py` manages input. Static data trong `assets/` (`champions/`, `items/components/`, `digits/`), team compositions trong `comps/`. Runtime artifacts như `logs/`, `debug_frames/`, và `calibration.json` được generate và nên review trước khi commit.

Custom exceptions được centralized trong `exceptions.py` với proper hierarchy.

## Build, Test, and Development Commands

Dùng Windows virtual environment và install pinned dependencies:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Run the bot với `python main.py` hoặc load specific comp với `python main.py --comp comps\kaisa_fast8.json`. Dùng `python main.py --debug` để start overlay, `--diagnose` cho one-shot diagnostics, `--calibration-report` để inspect layout detection. Support scripts bao gồm `python calibrate.py`, `python capture_champions.py`, `python capture_items.py`, `python download_champions.py`, và `python download_items.py`.

Run tests với:

```powershell
pytest tests/ -v
```

## Coding Style & Naming Conventions

Follow existing style: 4-space indentation, type hints where practical, `snake_case` cho functions/modules/files, và `UPPER_SNAKE_CASE` cho constants. Keep modules focused; shared config belongs trong `config.py` hoặc data files dưới `comps/`. Match existing canonical names cho champions và items, ví dụ `KaiSa`, `ChoGath`, và `MissFortune`.

Mỗi module nên define `__all__` để explicitly declare public API.

## Testing Guidelines

Dùng pytest với package `tests/`. Run all tests với `pytest tests/ -v`. Tests use fixtures defined trong `tests/conftest.py`. New tests nên follow `test_<module>.py` naming convention. Mark slow tests với `@pytest.mark.slow` và integration tests với `@pytest.mark.integration`.

## Commit & Pull Request Guidelines

Git history dùng Conventional Commit style, ví dụ `feat: ...`; continue với prefixes như `feat:`, `fix:`, và `chore:` trong imperative mood. Keep PRs focused, describe gameplay-visible changes, list validation steps, và link relevant issue hoặc roadmap item. Include screenshots khi modifying overlay output, calibration UX, hoặc captured assets.

## Configuration Notes

`board.py` module supports dynamic resolution scaling cho non-standard resolutions. Dùng `get_scale_factor()` và `scale_coordinate()` functions cho resolution-aware coordinate handling. Prefer JSON hoặc asset updates over embedding data trong code khi changing comps, templates, hoặc manifests.

---

## 📚 Documentation Tiếng Việt

Tất cả documentation đã được dịch sang tiếng Việt:

| File                                                 | Mục Đích                     |
| ---------------------------------------------------- | ---------------------------- |
| [`KONDUCTOR.md`](KONDUCTOR.md)                       | Main contract — đọc đầu tiên |
| [`docs/KONDUCTOR_SETUP.md`](docs/KONDUCTOR_SETUP.md) | Hướng dẫn sử dụng Konductor  |
| [`docs/CHECK_IN.md`](docs/CHECK_IN.md)               | Theo dõi tiến độ session     |
| [`docs/GUARDRAILS.md`](docs/GUARDRAILS.md)           | Quy tắc an toàn cho AI       |
| [`docs/CUSTOM_SKILLS.md`](docs/CUSTOM_SKILLS.md)     | Custom skills cho TFT bot    |

**Note:** Code và technical terms giữ nguyên tiếng Anh để dễ search và debug.
