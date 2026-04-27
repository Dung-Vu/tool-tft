# TFT Bot V5 Core - Auto Chess Automation

Computer vision automation bot for Teamfight Tactics (TFT) Set 17 (Space Gods).

**Focus:** Auto buy champions, roll/reroll, positioning.

---

## 🇻🇳 Documentation Tiếng Việt

| File                                       | Mục Đích          |
| ------------------------------------------ | ----------------- |
| [`KONDUCTOR.md`](KONDUCTOR.md)             | Main contract     |
| [`docs/CHECK_IN.md`](docs/CHECK_IN.md)     | Progress tracking |
| [`docs/GUARDRAILS.md`](docs/GUARDRAILS.md) | Safety rules      |

---

## ⚡ Quick Start

### Prerequisites

- **Windows 10/11** (64-bit)
- **Python 3.11-3.13** (64-bit)
- **TFT Game Client** in **1920x1080 Borderless Windowed**

### Installation

```powershell
# Create virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

### Running the Bot

```powershell
# Default comp
python main.py

# Custom comp
python main.py --comp comps\kaisa_fast8.json

# Dry-run (no inputs)
python main.py --dry-run

# Auto mode ON ngay khi mo bot
python main.py --auto-start

# Giong test_shop_buy.py: OCR-only + full monitor capture
python main.py --auto-start --shop-ocr-only --full-monitor-capture

# Tat che do mac dinh (neu can)
python main.py --no-auto-start --no-shop-ocr-only --no-full-monitor-capture
```

### Desktop UI (Recommended for easier control)

```powershell
python launcher_ui.py
```

UI features:

- Select comp from dropdown
- Edit buy-rules with champion multi-select lists
- Start/Stop bot without typing commands
- Live output console in the same window

### Hotkeys

| Key     | Action                 |
| ------- | ---------------------- |
| `F1`    | Toggle AUTO MODE       |
| `SPACE` | Manual round           |
| `D`     | Refresh shop           |
| `F`     | Buy XP                 |
| `B`     | Toggle AUTO-BUY on/off |
| `ESC`   | Quit                   |

**Auto-buy:** Khi tắt (AUTO-OFF), bot sẽ không tự động mua tướng nữa. Bật lại bằng cách press `B`.

---

## 📁 Project Structure (Core)

```
d:\tool-tft\
├── main.py              # Entry point
├── vision_core.py       # Shop/champion detection
├── game_state.py        # State machine
├── strategy.py          # Economy, positioning
├── config.py            # Champion database
├── board.py             # Coordinates
├── input_handler.py     # Mouse/keyboard
├── bot_types.py         # Data types
├── item_data.py         # Item recipes
├── exceptions.py        # Exceptions
│
├── assets/
│   ├── champions/       # 65 PNG templates
│   ├── items/components/ # 10 components
│   └── digits/          # OCR templates
│
├── comps/*.json         # Team compositions
├── tests/               # Test suite (37 tests)
│
├── archives/            # Archived files (deprecated)
└── logs/                # Runtime logs
```

---

## 🎮 Compositions

| File                | Name             | Tier | Strategy        |
| ------------------- | ---------------- | ---- | --------------- |
| `kaisa_fast8.json`  | Kai'Sa Fast 8    | A    | AD carry fast-8 |
| `nova_kindred.json` | N.O.V.A. Kindred | A    | AD reroll       |
| `nova_graves.json`  | N.O.V.A. Graves  | A    | AD frontline    |
| `custom_comp.json`  | Custom           | -    | Default         |

### Create Custom Comp

```json
{
    "name": "My Comp",
    "champions": ["KaiSa", "Kindred", "Nunu"],
    "carry": "KaiSa",
    "board_positions": {
        "KaiSa": [3, 3],
        "Kindred": [3, 5],
        "Nunu": [5, 3]
    },
    "economy": {
        "strategy": "fast_8",
        "interest_floor": 50,
        "panic_hp": 35
    },
    "item_priority": {
        "KaiSa": ["InfinityEdge", "GiantSlayer"]
    }
}
```

---

## 🔧 Configuration

### Economy

| Key              | Description       | Default |
| ---------------- | ----------------- | ------- |
| `strategy`       | fast_8, slow_roll | fast_8  |
| `interest_floor` | Gold threshold    | 50      |
| `panic_hp`       | HP for panic mode | 35      |

### Positioning

| Key             | Description      | Default  |
| --------------- | ---------------- | -------- |
| `default_mode`  | adaptive, spread | adaptive |
| `anti_assassin` | Protect carry    | true     |
| `anti_shroud`   | Dodge shroud     | true     |

---

## 🧪 Testing

```powershell
pytest tests/ -v
```

**All 37 tests passing.**

---

## 🛠️ Troubleshooting

### "No champion templates found"

Place PNG images in `assets/champions/`. Name format: `KaiSa.png`, `ChoGath.png`.

### "Bot not buying"

1. Run with `--dry-run` to see planned actions
2. Check comp file has correct champion names
3. Ensure TFT window is in focus

### Logs

- `logs/tft_bot.log` - Activity log
- `debug_frames/` - Screenshots

---

## 🔒 Security

- Uses **SendInput** (Windows API)
- No memory injection
- Vision-only detection
- Random delays (anti-detection)

---

## ⚠️ Disclaimer

Educational purposes only. May violate Riot ToS. Use at own risk.

---

## 📄 License

Provided as-is for educational purposes.
