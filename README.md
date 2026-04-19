# TFT Bot V5 - Auto Chess Automation

A computer vision-powered automation bot for Teamfight Tactics (TFT) Set 17 (Space Gods).

---

## 🇻🇳 Documentation Tiếng Việt

Project này dùng **Konductor Workflow** cho AI agent memory. Tất cả documentation đã được dịch sang tiếng Việt:

| File                                                 | Mục Đích                        |
| ---------------------------------------------------- | ------------------------------- |
| [`KONDUCTOR.md`](KONDUCTOR.md)                       | ⭐ Main contract — đọc đầu tiên |
| [`docs/KONDUCTOR_SETUP.md`](docs/KONDUCTOR_SETUP.md) | Hướng dẫn sử dụng Konductor     |
| [`docs/CHECK_IN.md`](docs/CHECK_IN.md)               | Theo dõi tiến độ session        |
| [`docs/GUARDRAILS.md`](docs/GUARDRAILS.md)           | Quy tắc an toàn cho AI          |
| [`docs/CUSTOM_SKILLS.md`](docs/CUSTOM_SKILLS.md)     | Custom skills cho TFT bot       |

**Note:** Code và technical terms giữ nguyên tiếng Anh để dễ search và debug.

---

## 🧠 Konductor Workflow Integration

This project uses **Konductor Workflow** for AI agent memory and coordination. AI agents and developers should:

1. **Read first:** `@KONDUCTOR.md` — main contract (role, stack, rules)
2. **Check current task:** `docs/CHECK_IN.md` — session progress
3. **Review memory:** `.konductor/memory/` — constraints, decisions, vision

See [`docs/KONDUCTOR_SETUP.md`](docs/KONDUCTOR_SETUP.md) for detailed usage guide.

---

## ⚡ Quick Start

### Prerequisites

- **Windows 10/11** (64-bit)
- **Python 3.11-3.13** (64-bit)
- **TFT Game Client** running in **1920x1080 Borderless Windowed** mode
- **League Client** running (optional, for LCU API features)

### Installation

1. **Clone or download** this repository:

    ```powershell
    cd d:\tool-tft
    ```

2. **Run the setup wizard** (recommended):

    ```powershell
    python setup.py
    ```

    Or for non-interactive installation:

    ```powershell
    python setup.py --auto
    ```

3. **Manual installation** (if not using setup wizard):

    a. Create virtual environment:

    ```powershell
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    ```

    b. Install dependencies:

    ```powershell
    pip install -r requirements.txt
    ```

    c. Download champion templates:

    ```powershell
    python download_champions.py
    ```

    d. Download item templates:

    ```powershell
    python download_items.py
    ```

### First-Time Setup

1. **Run calibration** (recommended for best accuracy):

    ```powershell
    python calibrate.py
    ```

    Follow the on-screen instructions to calibrate:
    - Shop slots (5 positions)
    - Bench slots (9 positions)
    - Item bench slots (10 positions)
    - Board hex coordinates
    - OCR regions (gold, level, stage, timer, HP, carousel)

2. **Verify setup** with diagnostic mode:

    ```powershell
    python main.py --diagnose
    ```

    This will capture a snapshot and show detection results.

3. **Check calibration status**:
    ```powershell
    python main.py --calibration-report
    ```

### Running the Bot

**Basic usage** (loads default comp):

```powershell
python main.py
```

**Load a specific composition**:

```powershell
python main.py --comp comps\kaisa_fast8.json
```

**Debug mode** (with overlay):

```powershell
python main.py --debug
```

**Dry-run mode** (no inputs sent to game):

```powershell
python main.py --dry-run
```

### Hotkeys

| Key     | Action                                         |
| ------- | ---------------------------------------------- |
| `F1`    | Toggle **AUTO MODE** (bot automation)          |
| `F2`    | Toggle **DEBUG OVERLAY** (visual feedback)     |
| `F3`    | Dump **SNAPSHOT DIAGNOSTICS** (debug info)     |
| `F4`    | Toggle **LCU API** (League client integration) |
| `SPACE` | Manual planning cycle (trigger round logic)    |
| `R`     | Reroll shop (press D in game)                  |
| `F`     | Buy XP (press F in game)                       |
| `ESC`   | Stop bot immediately                           |

## 📁 Project Structure

```
d:\tool-tft\
├── main.py                 # Main entry point
├── vision/                 # Vision package (modular)
│   ├── __init__.py        # Public API exports
│   ├── window.py          # Window detection
│   └── regions.py         # UI region definitions
├── vision_core.py          # Core vision functions
├── game_state.py           # Game state machine
├── strategy.py             # Economy, items, positioning AI
├── config.py               # Champion database & comp loader
├── board.py                # Board coordinates & UI regions
├── input_handler.py        # Mouse/keyboard input (SendInput)
├── lcu_connector.py        # League Client API integration
├── data_fusion.py          # LCU + Vision data fusion
├── analytics.py            # Round/game logging (JSONL)
├── calibrate.py            # Calibration tool
├── item_data.py            # Item recipes & components
├── bot_types.py            # Shared data types
├── exceptions.py           # Custom exceptions
├── overlay.py              # Debug overlay renderer
├── runtime_validation.py   # Startup validation checks
│
├── assets/
│   ├── champions/          # Champion template images
│   ├── items/
│   │   └── components/     # Item component templates
│   ├── digits/             # Digit templates for OCR
│   └── ui/                 # UI element templates
│
├── comps/                  # Composition configurations
│   ├── custom_comp.json    # Default comp
│   ├── kaisa_fast8.json    # AD fast-8 comp
│   ├── hanh_tinh_nami.json # Nami comp
│   └── ...
│
├── logs/                   # Runtime logs (generated)
│   ├── tft_bot.log         # Main bot log
│   ├── tft_rounds.jsonl    # Round-by-round analytics
│   └── tft_games.jsonl     # Game summaries
│
├── debug_frames/           # Debug screenshots (generated)
├── calibration.json        # Custom calibration (generated)
│
├── KONDUCTOR.md            # ⭐ AI agent contract (READ FIRST)
├── KONDUCTOR_SETUP.md      # Konductor usage guide
├── docs/
│   ├── CHECK_IN.md         # Session progress & tasks
│   ├── CUSTOM_SKILLS.md    # Project-specific skills
│   └── GUARDRAILS.md       # AI agent guardrails
└── .konductor/
    ├── KONDUCTOR_VERSION.json
    └── memory/
        ├── KONDUCTOR_MEMORY.md       # Constraints & anti-patterns
        ├── KONDUCTOR_VISION_ROADMAP.md # Vision & goals
        └── KONDUCTOR_ADR_HISTORY.md  # Architecture decisions
```

## 🎮 Compositions

### Available Comps

| File                  | Name             | Tier | Strategy               |
| --------------------- | ---------------- | ---- | ---------------------- |
| `kaisa_fast8.json`    | Kai'Sa Fast 8    | A    | Fast level 8, AD carry |
| `hanh_tinh_nami.json` | Celestial Nami   | B    | AP support flex        |
| `nova_kindred.json`   | N.O.V.A. Kindred | A    | AD reroll              |
| `nova_graves.json`    | N.O.V.A. Graves  | A    | AD frontline           |
| `test_1cost.json`     | Test 1-Cost      | C    | Testing/slow roll      |

### Creating Custom Comps

Create a new JSON file in `comps/`:

```json
{
    "name": "My Custom Comp",
    "description": "Description of the strategy",
    "tier": "A",
    "champions": ["Champion1", "Champion2", "Champion3"],
    "carry": "Champion1",
    "board_positions": {
        "Champion1": [3, 3],
        "Champion2": [3, 5]
    },
    "level_targets": {
        "stage_2": 4,
        "stage_3": 6,
        "stage_4": 8,
        "stage_5": 9
    },
    "economy": {
        "strategy": "fast_8",
        "interest_floor": 50,
        "panic_hp": 35,
        "roll_down_to": 20
    },
    "item_priority": {
        "Champion1": ["InfinityEdge", "GiantSlayer"]
    },
    "carousel_priority": ["BFSword", "RecurveBow", "SparringGloves"]
}
```

## 🔧 Configuration

### Economy Settings

| Key               | Description                                         | Default  |
| ----------------- | --------------------------------------------------- | -------- |
| `strategy`        | Economy style (`fast_8`, `slow_roll`, `level_bias`) | `fast_8` |
| `interest_floor`  | Gold threshold for interest                         | `50`     |
| `panic_hp`        | HP threshold for panic mode                         | `35`     |
| `panic_hold_gold` | Gold to hold in panic mode                          | `10`     |
| `panic_roll_gold` | Gold to roll in panic mode                          | `16`     |
| `roll_down_to`    | Gold target when rolling down                       | `20`     |
| `slow_roll_level` | Level for slow rolling                              | `7`      |

### Positioning Settings

| Key             | Description                                       | Default    |
| --------------- | ------------------------------------------------- | ---------- |
| `default_mode`  | Positioning mode (`adaptive`, `spread`, `corner`) | `adaptive` |
| `anti_assassin` | Enable anti-assassin positioning                  | `true`     |
| `anti_shroud`   | Enable anti-shroud positioning                    | `true`     |

## 🛠️ Troubleshooting

### Common Issues

#### "No champion templates found"

**Solution**: Download templates:

```powershell
python download_champions.py
# or
python capture_champions.py
```

#### "Missing item templates"

**Solution**: Download item components:

```powershell
python download_items.py
# or
python capture_items.py
```

#### "Calibration warning: missing core keys"

**Solution**: Run calibration:

```powershell
python calibrate.py
```

#### "OCR not detecting gold/level/stage"

**Solutions**:

1. Ensure TFT is running at **1920x1080 Borderless**
2. Run `python calibrate.py` to recalibrate OCR regions
3. Check that the game HUD is visible (not hidden by overlays)
4. Adjust thresholds in `vision_core.py` if needed

#### "Bot not clicking/buying"

**Solutions**:

1. Run with `--dry-run` to see planned actions
2. Check that TFT window is in focus
3. Ensure calibration.json has correct coordinates
4. Run `python main.py --diagnose` for detailed diagnostics

#### "LCU API not connected"

**Note**: This is optional. The bot works in vision-only mode.

- Ensure League Client is running
- Check that you're logged in
- LCU features enhance data but aren't required

### Diagnostic Commands

```powershell
# Full diagnostic snapshot
python main.py --diagnose

# Calibration status report
python main.py --calibration-report

# Dry-run (no inputs sent)
python main.py --dry-run

# Debug overlay
python main.py --debug
```

### Log Files

- `logs/tft_bot.log` - Main bot activity log
- `logs/tft_rounds.jsonl` - Round-by-round analytics
- `logs/tft_games.jsonl` - Game summaries
- `debug_frames/` - Debug screenshots with overlays

## 🧪 Testing

Run the test suite:

```powershell
pytest tests/ -v
```

Run specific test categories:

```powershell
pytest tests/ -v -m "not slow"  # Skip slow tests
pytest tests/ -v -m integration  # Run integration tests only
```

## 📝 Advanced Usage

### Custom Capture Modes

```powershell
# Auto-detect TFT window (default)
python main.py --capture-mode auto

# Force primary monitor
python main.py --capture-mode primary

# Capture all monitors
python main.py --capture-mode all
```

### Analytics

The bot logs detailed analytics to JSONL files:

**Round logs** (`logs/tft_rounds.jsonl`):

```json
{"round": 1, "stage": "2-1", "gold": 50, "level": 5, "hp": 100, ...}
```

**Game logs** (`logs/tft_games.jsonl`):

```json
{"game_id": "abc123", "placement": 1, "augments": [...], "duration": 1800, ...}
```

### LCU API Integration

When the League Client is running, the bot can:

- Read game state directly from LCU
- Get augment selections
- Track player stats
- Sync with game events

Toggle with `F4` during runtime.

## 🔒 Security & Anti-Detection

- Uses **SendInput** (not pyautogui) for human-like input
- Random delays between actions
- No memory injection or DLL hooks
- Vision-only detection (no game file modification)

## 📚 Resources

- [AGENTS.md](AGENTS.md) - Development guidelines
- [BIG_UPDATE_V5_ROADMAP.md](BIG_UPDATE_V5_ROADMAP.md) - V5 feature overview
- [BUGFIXES_SUMMARY.md](BUGFIXES_SUMMARY.md) - Bug fixes and patches

## 🤝 Contributing

1. Follow existing code style (4-space indent, type hints, snake_case)
2. Add tests for new features
3. Update documentation
4. Use conventional commits (`feat:`, `fix:`, `chore:`)

## ⚠️ Disclaimer

This bot is for **educational purposes only**. Using automation in ranked games may violate Riot Games' Terms of Service. Use at your own risk.

## 📄 License

This project is provided as-is for educational and research purposes.
